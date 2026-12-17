//=============================================================================
//
// Hanoch - Citizen Scanner
//
// A non-lethal "weapon". Primary fire scans whatever Frank is looking at.
// If it is an NPC with a citizen ID, the ID and current health are shown on screen.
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

	Vector vecStart = pOwner->Weapon_ShootPosition();
	Vector vecForward;
	pOwner->EyeVectors( &vecForward );

	trace_t tr;
	UTIL_TraceLine( vecStart, vecStart + vecForward * hanoch_scanner_range.GetFloat(),
		MASK_SHOT, pOwner, COLLISION_GROUP_NONE, &tr );

	CBaseEntity *pTarget = tr.m_pEnt;
	if ( !pTarget || !pTarget->IsNPC() )
	{
		ShowReadout( pOwner, "NO TARGET", false );
		return;
	}

	const char *pszID = pTarget->GetContextValue( "citizenid" );
	if ( pszID && pszID[0] )
	{
		char szText[96];
		Q_snprintf( szText, sizeof( szText ), "Citizen #%s\nHealth: %d / %d",
			pszID, pTarget->GetHealth(), pTarget->GetMaxHealth() );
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

	hudtextparms_t params;
	Q_memset( &params, 0, sizeof( params ) );
	params.x = -1.0f;	// centred
	params.y = 0.6f;
	params.effect = 0;
	params.r1 = bFound ? 120 : 255;
	params.g1 = bFound ? 200 : 140;
	params.b1 = bFound ? 255 : 80;
	params.a1 = 255;
	params.fadeinTime = 0.05f;
	params.fadeoutTime = 0.5f;
	params.holdTime = 2.0f;
	params.channel = SCANNER_HUD_CHANNEL;

	UTIL_HudMessage( pPlayer, params, pszText );
}
