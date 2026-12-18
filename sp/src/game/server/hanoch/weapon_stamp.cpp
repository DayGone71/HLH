//=============================================================================
//
// Hanoch - Permit Stamp
//
// A non-lethal "weapon". Primary fire stamps the citizen Frank is looking at,
// at arm's length. Each stamp toggles that citizen's permit:
//
//   no permit  ->  permit:1   fires the NPC's OnUser2   (green "PERMIT GRANTED")
//   permit:1   ->  permit:0   fires the NPC's OnUser3   (orange "PERMIT REVOKED")
//
// The permit is a response context on the NPC, so maps read it with the stock
// Mapbase entity filter_activator_context (ResponseContext "permit:1").
// Only NPCs with a citizen ID can be stamped. See hanoch_tools.h.
//
//=============================================================================

#include "cbase.h"
#include "basehlcombatweapon.h"
#include "player.h"
#include "in_buttons.h"
#include "hanoch_tools.h"

// memdbgon must be the last include file in a .cpp file!!!
#include "tier0/memdbgon.h"

#define STAMP_REFIRE		0.8f	// Seconds between stamps
#define STAMP_HUD_CHANNEL	3		// Same channel as the scanner, so readouts replace each other

#define STAMP_SOUND_GRANT	"buttons/combine_button1.wav"
#define STAMP_SOUND_REVOKE	"buttons/combine_button2.wav"
#define STAMP_SOUND_DENY	"buttons/combine_button_locked.wav"

static ConVar hanoch_stamp_range( "hanoch_stamp_range", "96", FCVAR_CHEAT, "How far the permit stamp reaches, in units (96 is about arm's length)." );

class CWeaponStamp : public CBaseHLCombatWeapon
{
	DECLARE_CLASS( CWeaponStamp, CBaseHLCombatWeapon );
public:
	DECLARE_SERVERCLASS();
	DECLARE_DATADESC();

	void	Precache( void );
	void	ItemPostFrame( void );
	void	PrimaryAttack( void );
	void	SecondaryAttack( void ) {}

	bool	HasAnyAmmo( void ) { return true; }
	bool	HasPrimaryAmmo( void ) { return true; }
	bool	CanBeSelected( void ) { return true; }
};

IMPLEMENT_SERVERCLASS_ST( CWeaponStamp, DT_WeaponStamp )
END_SEND_TABLE()

BEGIN_DATADESC( CWeaponStamp )
END_DATADESC()

LINK_ENTITY_TO_CLASS( weapon_stamp, CWeaponStamp );
PRECACHE_WEAPON_REGISTER( weapon_stamp );

void CWeaponStamp::Precache( void )
{
	BaseClass::Precache();
	PrecacheSound( STAMP_SOUND_GRANT );
	PrecacheSound( STAMP_SOUND_REVOKE );
	PrecacheSound( STAMP_SOUND_DENY );
}

void CWeaponStamp::ItemPostFrame( void )
{
	CBasePlayer *pOwner = ToBasePlayer( GetOwner() );
	if ( !pOwner )
		return;

	if ( ( pOwner->m_nButtons & IN_ATTACK ) && m_flNextPrimaryAttack <= gpGlobals->curtime )
	{
		PrimaryAttack();
	}
	else
	{
		WeaponIdle();
	}
}

//-----------------------------------------------------------------------------
// Stamp what the player is looking at: toggle its permit.
//-----------------------------------------------------------------------------
void CWeaponStamp::PrimaryAttack( void )
{
	CBasePlayer *pOwner = ToBasePlayer( GetOwner() );
	if ( !pOwner )
		return;

	m_flNextPrimaryAttack = gpGlobals->curtime + STAMP_REFIRE;

	SendWeaponAnim( ACT_VM_HITCENTER );
	pOwner->SetAnimation( PLAYER_ATTACK1 );
	SetWeaponIdleTime( gpGlobals->curtime + GetViewModelSequenceDuration() );

	CBaseEntity *pTarget = Hanoch_ToolTarget( pOwner, hanoch_stamp_range.GetFloat() );
	if ( !pTarget )
	{
		EmitSound( STAMP_SOUND_DENY );
		Hanoch_Readout( pOwner, "TOO FAR", 255, 140, 80, STAMP_HUD_CHANNEL );
		return;
	}

	const char *pszID = Hanoch_CitizenID( pTarget );
	if ( !pszID )
	{
		EmitSound( STAMP_SOUND_DENY );
		Hanoch_Readout( pOwner, "UNREGISTERED\nCannot stamp", 255, 140, 80, STAMP_HUD_CHANNEL );
		return;
	}

	char szText[96];
	if ( Hanoch_HasPermit( pTarget ) )
	{
		pTarget->AddContext( HANOCH_CTX_PERMIT ":0" );
		EmitSound( STAMP_SOUND_REVOKE );
		Q_snprintf( szText, sizeof( szText ), "Citizen #%s\nPERMIT REVOKED", pszID );
		Hanoch_Readout( pOwner, szText, 255, 170, 60, STAMP_HUD_CHANNEL );
		Hanoch_FireUser( pTarget, 3, pOwner, this );
	}
	else
	{
		pTarget->AddContext( HANOCH_CTX_PERMIT ":1" );
		EmitSound( STAMP_SOUND_GRANT );
		Q_snprintf( szText, sizeof( szText ), "Citizen #%s\nPERMIT GRANTED", pszID );
		Hanoch_Readout( pOwner, szText, 130, 255, 140, STAMP_HUD_CHANNEL );
		Hanoch_FireUser( pTarget, 2, pOwner, this );
	}
}
