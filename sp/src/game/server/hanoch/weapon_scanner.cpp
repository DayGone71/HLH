//=============================================================================
//
// Hanoch - Citizen Scanner
//
// A non-lethal "weapon". Primary fire scans whatever Frank is looking at.
// If it is an NPC with a citizen ID, the ID and current health are always
// shown, plus ONE more data line, and the NPC's OnUser1 output fires (see
// hanoch_tools.h).
//
// Secondary fire cycles that data line:
//   Occupation   NPC context "occupation"   (what they are good at)
//   Status       NPC context "status"       (how they are feeling)
//   Permit       NPC context "permit"       (YES / NONE)
// Underscores in a context value show as spaces, so in Hammer:
//   ResponseContext  "citizenid:3,occupation:Dark_matter_technician,status:Calm"
//
// Citizen IDs are set per NPC in Hammer with the standard ResponseContext
// keyvalue, for example:   ResponseContext   "citizenid:1"
// This works on any NPC without changing the NPC's own code.
//
//=============================================================================

#include "cbase.h"
#include "basehlcombatweapon.h"
#include "player.h"
#include "in_buttons.h"
#include "hanoch_tools.h"

// memdbgon must be the last include file in a .cpp file!!!
#include "tier0/memdbgon.h"

#define SCANNER_REFIRE			0.6f	// Seconds between scans
#define SCANNER_HUD_CHANNEL		3
#define SCANNER_MODE_REFIRE		0.35f

enum ScannerMode_t
{
	SCANNER_MODE_OCCUPATION = 0,
	SCANNER_MODE_STATUS,
	SCANNER_MODE_PERMIT,
	SCANNER_MODE_COUNT
};

static const char *s_ScannerModeNames[SCANNER_MODE_COUNT] = { "Occupation", "Status", "Permit" };
static const char *s_ScannerModeContexts[SCANNER_MODE_COUNT] = { "occupation", "status", HANOCH_CTX_PERMIT };

static ConVar hanoch_scanner_range( "hanoch_scanner_range", "256", FCVAR_CHEAT, "How far the citizen scanner reaches, in units (256 is about 5 metres)." );

class CWeaponScanner : public CBaseHLCombatWeapon
{
	DECLARE_CLASS( CWeaponScanner, CBaseHLCombatWeapon );
public:
	DECLARE_SERVERCLASS();
	DECLARE_DATADESC();

	void	Precache( void );
	void	ItemPostFrame( void );
	void	PrimaryAttack( void );
	void	SecondaryAttack( void );

	// The scanner never runs out and is never "empty"
	bool	HasAnyAmmo( void ) { return true; }
	bool	HasPrimaryAmmo( void ) { return true; }
	bool	CanBeSelected( void ) { return true; }

	CWeaponScanner() { m_iMode = SCANNER_MODE_OCCUPATION; }

private:
	void	ShowReadout( CBasePlayer *pPlayer, const char *pszText, bool bFound );
	void	DataLine( CBaseEntity *pNPC, char *pszOut, int nOutSize );

	int		m_iMode;
};

IMPLEMENT_SERVERCLASS_ST( CWeaponScanner, DT_WeaponScanner )
END_SEND_TABLE()

BEGIN_DATADESC( CWeaponScanner )
	DEFINE_FIELD( m_iMode, FIELD_INTEGER ),
END_DATADESC()

LINK_ENTITY_TO_CLASS( weapon_scanner, CWeaponScanner );
PRECACHE_WEAPON_REGISTER( weapon_scanner );

void CWeaponScanner::Precache( void )
{
	BaseClass::Precache();
	PrecacheScriptSound( "NPC_CScanner.TakePhoto" );
	PrecacheScriptSound( "HL2Player.UseDeny" );
	PrecacheScriptSound( "Weapon_Pistol.Empty" );
}

//-----------------------------------------------------------------------------
// Simple fire handling: no ammo, no reload.
//-----------------------------------------------------------------------------
void CWeaponScanner::ItemPostFrame( void )
{
	CBasePlayer *pOwner = ToBasePlayer( GetOwner() );
	if ( !pOwner )
		return;

	if ( ( pOwner->m_nButtons & IN_ATTACK ) && m_flNextPrimaryAttack <= gpGlobals->curtime )
	{
		PrimaryAttack();
	}
	else if ( ( pOwner->m_nButtons & IN_ATTACK2 ) && m_flNextSecondaryAttack <= gpGlobals->curtime )
	{
		SecondaryAttack();
	}
	else
	{
		WeaponIdle();
	}
}

//-----------------------------------------------------------------------------
// Scan what the player is looking at.
//-----------------------------------------------------------------------------
void CWeaponScanner::PrimaryAttack( void )
{
	CBasePlayer *pOwner = ToBasePlayer( GetOwner() );
	if ( !pOwner )
		return;

	m_flNextPrimaryAttack = gpGlobals->curtime + SCANNER_REFIRE;

	SendWeaponAnim( ACT_VM_SECONDARYATTACK );
	pOwner->SetAnimation( PLAYER_ATTACK1 );
	SetWeaponIdleTime( gpGlobals->curtime + GetViewModelSequenceDuration() );

	CBaseEntity *pTarget = Hanoch_ToolTarget( pOwner, hanoch_scanner_range.GetFloat() );
	if ( !pTarget )
	{
		ShowReadout( pOwner, "NO TARGET", false );
		return;
	}

	// Let the map react to the scan (NPC's OnUser1), registered or not.
	Hanoch_FireUser( pTarget, 1, pOwner, this );

	const char *pszID = Hanoch_CitizenID( pTarget );
	if ( pszID )
	{
		char szText[128];
		char szData[96];
		DataLine( pTarget, szData, sizeof( szData ) );
		Q_snprintf( szText, sizeof( szText ), "Citizen #%s\nHealth: %d / %d\n%s",
			pszID, pTarget->GetHealth(), pTarget->GetMaxHealth(), szData );
		ShowReadout( pOwner, szText, true );
	}
	else
	{
		ShowReadout( pOwner, "UNREGISTERED", false );
	}
}

//-----------------------------------------------------------------------------
// Secondary fire: switch which data line the scanner shows.
//-----------------------------------------------------------------------------
void CWeaponScanner::SecondaryAttack( void )
{
	CBasePlayer *pOwner = ToBasePlayer( GetOwner() );
	if ( !pOwner )
		return;

	m_flNextSecondaryAttack = gpGlobals->curtime + SCANNER_MODE_REFIRE;
	m_iMode = ( m_iMode + 1 ) % SCANNER_MODE_COUNT;

	EmitSound( "Weapon_Pistol.Empty" );
	char szText[64];
	Q_snprintf( szText, sizeof( szText ), "SCANNER MODE\n%s", s_ScannerModeNames[m_iMode] );
	Hanoch_Readout( pOwner, szText, 120, 200, 255, SCANNER_HUD_CHANNEL );
}

//-----------------------------------------------------------------------------
// The third line of the readout, for the current mode.
//-----------------------------------------------------------------------------
void CWeaponScanner::DataLine( CBaseEntity *pNPC, char *pszOut, int nOutSize )
{
	int iMode = clamp( m_iMode, 0, SCANNER_MODE_COUNT - 1 );
	if ( iMode == SCANNER_MODE_PERMIT )
	{
		Q_snprintf( pszOut, nOutSize, "Permit: %s", Hanoch_HasPermit( pNPC ) ? "YES" : "NONE" );
		return;
	}

	const char *pszValue = pNPC->GetContextValue( s_ScannerModeContexts[iMode] );
	char szValue[64];
	Q_strncpy( szValue, ( pszValue && pszValue[0] ) ? pszValue : "Unknown", sizeof( szValue ) );
	for ( char *p = szValue; *p; p++ )
	{
		if ( *p == '_' )
			*p = ' ';
	}
	Q_snprintf( pszOut, nOutSize, "%s: %s", s_ScannerModeNames[iMode], szValue );
}

//-----------------------------------------------------------------------------
// On-screen text in the middle of the screen, a little below the crosshair.
//-----------------------------------------------------------------------------
void CWeaponScanner::ShowReadout( CBasePlayer *pPlayer, const char *pszText, bool bFound )
{
	EmitSound( bFound ? "NPC_CScanner.TakePhoto" : "HL2Player.UseDeny" );

	if ( bFound )
		Hanoch_Readout( pPlayer, pszText, 120, 200, 255, SCANNER_HUD_CHANNEL );
	else
		Hanoch_Readout( pPlayer, pszText, 255, 140, 80, SCANNER_HUD_CHANNEL );
}
