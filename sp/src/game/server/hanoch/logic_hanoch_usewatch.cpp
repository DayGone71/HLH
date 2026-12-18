//=============================================================================
//
// Hanoch - logic_hanoch_usewatch
//
// Fires OnUsed when Frank presses +use (E) while looking at a named entity
// within reach. Stock HL2 NPCs like npc_metropolice have no "OnPlayerUse"
// output, so this gives any NPC one, without changing the NPC.
//
//   usetarget   name of the entity to watch (e.g. cp_officer)
//   userange    how close Frank must be, in units (default 96)
//   StartDisabled
//
//   Inputs:  Enable, Disable
//   Output:  OnUsed   (the player is the !activator)
//
//=============================================================================

#include "cbase.h"
#include "player.h"
#include "in_buttons.h"
#include "hanoch_tools.h"

// memdbgon must be the last include file in a .cpp file!!!
#include "tier0/memdbgon.h"

class CLogicHanochUseWatch : public CLogicalEntity
{
	DECLARE_CLASS( CLogicHanochUseWatch, CLogicalEntity );
	DECLARE_DATADESC();
public:
	CLogicHanochUseWatch();

	void	Spawn( void );
	void	WatchThink( void );

	void	InputEnable( inputdata_t &inputdata );
	void	InputDisable( inputdata_t &inputdata );

private:
	string_t	m_iszUseTarget;
	float		m_flUseRange;
	bool		m_bStartDisabled;
	bool		m_bEnabled;
	bool		m_bWasDown;

	COutputEvent	m_OnUsed;
};

LINK_ENTITY_TO_CLASS( logic_hanoch_usewatch, CLogicHanochUseWatch );

BEGIN_DATADESC( CLogicHanochUseWatch )
	DEFINE_KEYFIELD( m_iszUseTarget, FIELD_STRING, "usetarget" ),
	DEFINE_KEYFIELD( m_flUseRange, FIELD_FLOAT, "userange" ),
	DEFINE_KEYFIELD( m_bStartDisabled, FIELD_BOOLEAN, "StartDisabled" ),
	DEFINE_FIELD( m_bEnabled, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bWasDown, FIELD_BOOLEAN ),

	DEFINE_THINKFUNC( WatchThink ),

	DEFINE_INPUTFUNC( FIELD_VOID, "Enable", InputEnable ),
	DEFINE_INPUTFUNC( FIELD_VOID, "Disable", InputDisable ),

	DEFINE_OUTPUT( m_OnUsed, "OnUsed" ),
END_DATADESC()

CLogicHanochUseWatch::CLogicHanochUseWatch()
{
	m_flUseRange = 96.0f;
	m_bStartDisabled = false;
	m_bWasDown = false;
}

void CLogicHanochUseWatch::Spawn( void )
{
	m_bEnabled = !m_bStartDisabled;
	SetThink( &CLogicHanochUseWatch::WatchThink );
	SetNextThink( gpGlobals->curtime + 0.1f );
}

void CLogicHanochUseWatch::WatchThink( void )
{
	// Every tick, so a quick tap of E is never missed.
	SetNextThink( gpGlobals->curtime + gpGlobals->interval_per_tick );

	CBasePlayer *pPlayer = UTIL_GetLocalPlayer();
	if ( !pPlayer || !pPlayer->IsAlive() )
		return;

	bool bDown = ( pPlayer->m_nButtons & IN_USE ) != 0;
	bool bPressed = bDown && !m_bWasDown;
	m_bWasDown = bDown;

	if ( !bPressed || !m_bEnabled || m_iszUseTarget == NULL_STRING )
		return;

	CBaseEntity *pLooked = Hanoch_ToolTarget( pPlayer, m_flUseRange );
	if ( pLooked && pLooked->NameMatches( STRING( m_iszUseTarget ) ) )
		m_OnUsed.FireOutput( pPlayer, this );
}

void CLogicHanochUseWatch::InputEnable( inputdata_t &inputdata )
{
	m_bEnabled = true;
}

void CLogicHanochUseWatch::InputDisable( inputdata_t &inputdata )
{
	m_bEnabled = false;
}
