//=============================================================================
//
// Hanoch - Citizen Scanner
//
// A non-lethal "weapon". Primary fire scans whatever Frank is looking at.
// If it is an NPC with a citizen ID, the ID, current health and permit status
// are shown on screen, and the NPC's OnUser1 output fires (see hanoch_tools.h).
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
	void	SecondaryAttack( void ) {}

	// The scanner never runs out and is never "empty"
	bool	HasAnyAmmo( void ) { return true; }
	bool	HasPrimaryAmmo( void ) { return true; }
	bool	CanBeSelected( void ) { return true; }

private:
	void	ShowReadout( CBasePlayer *pPlayer, const char *pszText, bool bFound );
};

IMPLEMENT_SERVERCLASS_ST( CWeaponScanner, DT_WeaponScanner )
END_SEND_TABLE()

BEGIN_DATADESC( CWeaponScanner )
END_DATADESC()

LINK_ENTITY_TO_CLASS( weapon_scanner, CWeaponScanner );
PRECACHE_WEAPON_REGISTER( weapon_scanner );

void CWeaponScanner::Precache( void )
{
	BaseClass::Precache();
	PrecacheScriptSound( "NPC_CScanner.TakePhoto" );
	PrecacheScriptSound( "HL2Player.UseDeny" );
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
		Q_snprintf( szText, sizeof( szText ), "Citizen #%s\nHealth: %d / %d\nPermit: %s",
			pszID, pTarget->GetHealth(), pTarget->GetMaxHealth(),
			Hanoch_HasPermit( pTarget ) ? "YES" : "NONE" );
		ShowReadout( pOwner, szText, true );
	}
	else
	{
		ShowReadout( pOwner, "UNREGISTERED", false );
	}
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
