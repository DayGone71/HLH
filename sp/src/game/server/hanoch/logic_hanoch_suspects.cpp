//=============================================================================
//
// Hanoch - logic_hanoch_suspects
//
// Runs a room full of citizens for a "find the guilty one" puzzle.
// Place ONE of these in the map, plus a set of spot markers (info_target):
//
//   Wander spots   info_target named   spot_01, spot_02, ...      ("spots" keyvalue, default "spot_*")
//   Hide spots     info_target named   hide_spot_01_a, hide_spot_01_b, ...
//                  i.e. "hide_" + the name of the wander spot it belongs to + anything.
//                  A hide spot is where the suspect crouches when a citizen is
//                  standing on that wander spot, so put it a step (about 52 units)
//                  to one side of the wander spot.
//
// What it does:
//   * Spawns the citizens itself (citizen_1 .. citizen_N) on random wander spots,
//     each with a different face from the model pool, and ResponseContext
//     "citizenid:N" so the scanner reads them.
//   * Stop-and-go wandering: a citizen stands for a while, then walks to a FREE
//     wander spot. The wait is the average of two random rolls between waitmin
//     and waitmax, so it clusters in the middle and extremes are rare.
//   * Scanning a citizen (scanner fires their OnUser1, which is wired to our
//     "Scanned" input) stops them for "scanpause" seconds.
//   * Once the suspect has been scanned, looking straight at him makes him run
//     and hide behind the nearest citizen standing on a wander spot: he takes
//     whichever of that spot's hide spots puts the citizen between him and Frank.
//     The citizen used as cover holds still for "coverhold" seconds. While hiding
//     he re-checks every 1.5 seconds and moves again if Frank walked around.
//   * Every forced move counts (hiding or running off). After "hidesbeforecower"
//     forced moves he gives up and cowers, gun or not. With the threat weapon
//     out (the revolver) he also cowers straight away when no hide spot works;
//     without it he runs to the free spot furthest from Frank.
//   * Guns are scary: aiming the threat weapon at any citizen except the brave
//     one for "aimcower" seconds makes them cower. Innocents get back up after
//     "cowerrecover" seconds without a gun on them. The suspect stays down.
//   * Once down, the suspect confesses after "aimconfess" seconds of pressure:
//     Frank looking at him from within "confrontrange", or aiming the revolver
//     at him from anywhere.
//   * A shot from any clip weapon makes everyone except the "brave" citizen
//     run between spots for panicmin..panicmax seconds. The suspect never stops
//     running after the first shot.
//
// Outputs (the player is the !activator):
//   OnSuspectScanned   the suspect was scanned for the first time
//   OnSuspectHid       the suspect ran to a hide spot
//   OnSuspectCowered   the suspect gave up and cowers (no confession yet)
//   OnConfession       Frank confronted the cowering suspect and he confessed
//   OnSuspectKilled    the suspect died
//   OnInnocentKilled   any other citizen died
//   OnShotFired        Frank fired a clip weapon
//
//=============================================================================

#include "cbase.h"
#include "ai_basenpc.h"
#include "scripted.h"
#include "player.h"
#include "hanoch_tools.h"
#include "vstdlib/random.h"
#include <time.h>

// memdbgon must be the last include file in a .cpp file!!!
#include "tier0/memdbgon.h"

#define SUSPECTS_MAX_CITIZENS	8
#define SUSPECTS_MAX_SPOTS		48
#define SUSPECTS_MAX_HIDE		96
#define SUSPECTS_THINK			0.1f
#define SUSPECTS_RECHECK		1.5f	// seconds between hide re-checks
#define SUSPECTS_STUCK_TIME		15.0f	// give up on a walk after this long
#define SUSPECTS_PATH_CLEAR		40.0f	// a route must pass this far from other citizens and their routes

// scripted_sequence spawnflags: no interruptions + don't teleport at end
#define SUSPECTS_SS_MOVEFLAGS	( SF_SCRIPT_NOINTERRUPT | SF_SCRIPT_DONT_TELEPORT_AT_END )
#define SUSPECTS_SS_COWERFLAGS	( SF_SCRIPT_NOINTERRUPT | SF_SCRIPT_DONT_TELEPORT_AT_END | SF_SCRIPT_LOOP_IN_POST_IDLE )

static const char *s_DefaultModels =
	"group01/male_01,group01/male_02,group01/male_03,group01/male_04,group01/male_05,"
	"group01/male_06,group01/male_07,group01/male_08,group01/male_09,group01/female_01,"
	"group01/female_02,group01/female_03,group01/female_04,group01/female_06,group01/female_07";

ConVar hanoch_suspects_debug( "hanoch_suspects_debug", "0", FCVAR_NONE, "1 = print what the suspects controller decides to the console, 2 = also print gun aim timers." );

enum SuspectState_t
{
	SUS_STANDING = 0,	// standing still, waiting for the next move
	SUS_MOVING,			// walking or running to a wander spot
	SUS_HIDE_MOVE,		// suspect: running to a hide spot
	SUS_HIDING,			// suspect: crouched behind cover
	SUS_COWER,			// suspect: confessed, stays put
	SUS_DEAD,
};

class CLogicHanochSuspects : public CLogicalEntity
{
	DECLARE_CLASS( CLogicHanochSuspects, CLogicalEntity );
	DECLARE_DATADESC();
public:
	CLogicHanochSuspects();

	void	Spawn( void );
	void	Precache( void );
	void	Activate( void );
	void	SuspectsThink( void );

	void	InputScanned( inputdata_t &inputdata );
	void	InputEnable( inputdata_t &inputdata );
	void	InputDisable( inputdata_t &inputdata );

private:
	// setup
	void	CollectSpots( void );
	void	SpawnCitizens( void );
	const char *ModelPool( void );

	// helpers
	CAI_BaseNPC *Npc( int i );
	CBasePlayer *Player( void ) { return UTIL_GetLocalPlayer(); }
	bool	IsPanicking( int i );
	float	NextWait( int i );
	bool	SpotTaken( int s, int iExcept );
	bool	HideTaken( int h, int iExcept );
	int		PickWanderSpot( int i, bool bFarFromPlayer, bool bFarthest );
	bool	PathClear( int i, const Vector &vecTo );
	int		CoverAt( int s, int iExcept );
	int		FindHideSpot( int iSuspect, float flMinDot );
	float	HideDot( int h, const Vector &vecPlayer );
	float	YawTo( const Vector &from, const Vector &to );
	void	DebugLog( const char *pszFmt, ... );

	// actions
	void	MoveTo( int i, const Vector &vecPos, float flYaw, bool bRun );
	void	StopMoving( int i );
	void	ReleaseSpots( int i );
	void	ForceSuspect( void );
	void	Cower( void );
	void	CowerCitizen( int i );
	void	UpdateAim( void );
	bool	IsLookingAt( CBasePlayer *pPlayer, CAI_BaseNPC *pNPC, float flRange, float flDot );
	bool	IsAimedAt( CBasePlayer *pPlayer, CAI_BaseNPC *pNPC, float flRange, float flDot );
	Vector	GroundPos( const Vector &vecPos );

	// per-think
	void	CheckDeaths( void );
	void	CheckShots( void );
	void	UpdateSuspect( void );
	void	UpdateCitizen( int i );
	void	StartPendingScript( int i );

	// --- keyvalues ---
	string_t	m_iszSpots;
	string_t	m_iszHidePrefix;
	string_t	m_iszModels;
	string_t	m_iszThreatWeapon;
	int		m_nCitizens;
	int		m_nSuspect;			// citizen ID of the guilty one
	int		m_nBrave;			// citizen ID that never panics (0 = none)
	float	m_flWaitMin;
	float	m_flWaitMax;
	float	m_flScanPause;
	float	m_flLookGrace;
	float	m_flCoverHold;
	int		m_nHidesBeforeCower;
	float	m_flPanicMin;
	float	m_flPanicMax;
	float	m_flLookRange;
	float	m_flConfrontRange;
	float	m_flAimCower;
	float	m_flAimConfess;
	float	m_flCowerRecover;
	bool	m_bStartDisabled;

	// --- saved state ---
	bool	m_bEnabled;
	bool	m_bSpawned;
	EHANDLE	m_hNPC[SUSPECTS_MAX_CITIZENS];
	EHANDLE	m_hSS[SUSPECTS_MAX_CITIZENS];			// the scripted_sequence currently driving them
	int		m_iState[SUSPECTS_MAX_CITIZENS];
	int		m_iSpot[SUSPECTS_MAX_CITIZENS];			// wander spot held (at it or heading to it), -1 none
	int		m_iHide[SUSPECTS_MAX_CITIZENS];			// hide spot held, -1 none
	Vector	m_vecTarget[SUSPECTS_MAX_CITIZENS];
	float	m_flNextMove[SUSPECTS_MAX_CITIZENS];
	float	m_flHoldUntil[SUSPECTS_MAX_CITIZENS];	// used as cover: don't move before this
	float	m_flPanicUntil[SUSPECTS_MAX_CITIZENS];
	float	m_flMoveStart[SUSPECTS_MAX_CITIZENS];
	float	m_flPendingBegin[SUSPECTS_MAX_CITIZENS];	// 0 = nothing pending
	float	m_flAimTime[SUSPECTS_MAX_CITIZENS];		// seconds the gun has been on them, in a row
	float	m_flLastAimed[SUSPECTS_MAX_CITIZENS];

	bool	m_bSuspectScanned;
	bool	m_bSuspectForever;		// panics forever (after the first shot)
	bool	m_bConfessed;
	float	m_flConfessTime;
	int		m_nHideCount;
	int		m_iCover;				// citizen index used as cover, -1 none
	float	m_flNextForce;			// look trigger cooldown
	float	m_flHideUntil;
	float	m_flNextRecheck;

	EHANDLE	m_hLastWeapon;
	int		m_iLastClip;

	// --- rebuilt from the map on every load (sorted by name, so indices are stable) ---
	int		m_nSpots;
	Vector	m_vecSpot[SUSPECTS_MAX_SPOTS];
	int		m_nHide;
	Vector	m_vecHide[SUSPECTS_MAX_HIDE];
	int		m_iHideMain[SUSPECTS_MAX_HIDE];

	COutputEvent	m_OnSuspectScanned;
	COutputEvent	m_OnSuspectHid;
	COutputEvent	m_OnSuspectCowered;
	COutputEvent	m_OnConfession;
	COutputEvent	m_OnSuspectKilled;
	COutputEvent	m_OnInnocentKilled;
	COutputEvent	m_OnShotFired;
};

LINK_ENTITY_TO_CLASS( logic_hanoch_suspects, CLogicHanochSuspects );

BEGIN_DATADESC( CLogicHanochSuspects )
	DEFINE_KEYFIELD( m_iszSpots, FIELD_STRING, "spots" ),
	DEFINE_KEYFIELD( m_iszHidePrefix, FIELD_STRING, "hideprefix" ),
	DEFINE_KEYFIELD( m_iszModels, FIELD_STRING, "models" ),
	DEFINE_KEYFIELD( m_iszThreatWeapon, FIELD_STRING, "threatweapon" ),
	DEFINE_KEYFIELD( m_nCitizens, FIELD_INTEGER, "citizens" ),
	DEFINE_KEYFIELD( m_nSuspect, FIELD_INTEGER, "suspect" ),
	DEFINE_KEYFIELD( m_nBrave, FIELD_INTEGER, "brave" ),
	DEFINE_KEYFIELD( m_flWaitMin, FIELD_FLOAT, "waitmin" ),
	DEFINE_KEYFIELD( m_flWaitMax, FIELD_FLOAT, "waitmax" ),
	DEFINE_KEYFIELD( m_flScanPause, FIELD_FLOAT, "scanpause" ),
	DEFINE_KEYFIELD( m_flLookGrace, FIELD_FLOAT, "lookgrace" ),
	DEFINE_KEYFIELD( m_flCoverHold, FIELD_FLOAT, "coverhold" ),
	DEFINE_KEYFIELD( m_nHidesBeforeCower, FIELD_INTEGER, "hidesbeforecower" ),
	DEFINE_KEYFIELD( m_flPanicMin, FIELD_FLOAT, "panicmin" ),
	DEFINE_KEYFIELD( m_flPanicMax, FIELD_FLOAT, "panicmax" ),
	DEFINE_KEYFIELD( m_flLookRange, FIELD_FLOAT, "lookrange" ),
	DEFINE_KEYFIELD( m_flConfrontRange, FIELD_FLOAT, "confrontrange" ),
	DEFINE_KEYFIELD( m_flAimCower, FIELD_FLOAT, "aimcower" ),
	DEFINE_KEYFIELD( m_flAimConfess, FIELD_FLOAT, "aimconfess" ),
	DEFINE_KEYFIELD( m_flCowerRecover, FIELD_FLOAT, "cowerrecover" ),
	DEFINE_KEYFIELD( m_bStartDisabled, FIELD_BOOLEAN, "StartDisabled" ),

	DEFINE_FIELD( m_bEnabled, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bSpawned, FIELD_BOOLEAN ),
	DEFINE_AUTO_ARRAY( m_hNPC, FIELD_EHANDLE ),
	DEFINE_AUTO_ARRAY( m_hSS, FIELD_EHANDLE ),
	DEFINE_AUTO_ARRAY( m_iState, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_iSpot, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_iHide, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_vecTarget, FIELD_POSITION_VECTOR ),
	DEFINE_AUTO_ARRAY( m_flNextMove, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flHoldUntil, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flPanicUntil, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flMoveStart, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flPendingBegin, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flAimTime, FIELD_FLOAT ),
	DEFINE_AUTO_ARRAY( m_flLastAimed, FIELD_TIME ),
	DEFINE_FIELD( m_bSuspectScanned, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bSuspectForever, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bConfessed, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_flConfessTime, FIELD_FLOAT ),
	DEFINE_FIELD( m_nHideCount, FIELD_INTEGER ),
	DEFINE_FIELD( m_iCover, FIELD_INTEGER ),
	DEFINE_FIELD( m_flNextForce, FIELD_TIME ),
	DEFINE_FIELD( m_flHideUntil, FIELD_TIME ),
	DEFINE_FIELD( m_flNextRecheck, FIELD_TIME ),
	DEFINE_FIELD( m_hLastWeapon, FIELD_EHANDLE ),
	DEFINE_FIELD( m_iLastClip, FIELD_INTEGER ),

	DEFINE_THINKFUNC( SuspectsThink ),

	DEFINE_INPUTFUNC( FIELD_INTEGER, "Scanned", InputScanned ),
	DEFINE_INPUTFUNC( FIELD_VOID, "Enable", InputEnable ),
	DEFINE_INPUTFUNC( FIELD_VOID, "Disable", InputDisable ),

	DEFINE_OUTPUT( m_OnSuspectScanned, "OnSuspectScanned" ),
	DEFINE_OUTPUT( m_OnSuspectHid, "OnSuspectHid" ),
	DEFINE_OUTPUT( m_OnSuspectCowered, "OnSuspectCowered" ),
	DEFINE_OUTPUT( m_OnConfession, "OnConfession" ),
	DEFINE_OUTPUT( m_OnSuspectKilled, "OnSuspectKilled" ),
	DEFINE_OUTPUT( m_OnInnocentKilled, "OnInnocentKilled" ),
	DEFINE_OUTPUT( m_OnShotFired, "OnShotFired" ),
END_DATADESC()

CLogicHanochSuspects::CLogicHanochSuspects()
{
	m_nCitizens = 5;
	m_nSuspect = 5;
	m_nBrave = 2;
	m_flWaitMin = 4.0f;
	m_flWaitMax = 9.0f;
	m_flScanPause = 4.0f;
	m_flLookGrace = 2.0f;
	m_flCoverHold = 8.0f;
	m_nHidesBeforeCower = 3;
	m_flPanicMin = 10.0f;
	m_flPanicMax = 20.0f;
	m_flLookRange = 1200.0f;
	m_flConfrontRange = 160.0f;
	m_flAimCower = 2.5f;
	m_flAimConfess = 2.5f;
	m_flCowerRecover = 6.0f;
	m_bConfessed = false;
	m_flConfessTime = 0.0f;
	m_bStartDisabled = false;

	m_bSpawned = false;
	m_bSuspectScanned = false;
	m_bSuspectForever = false;
	m_nHideCount = 0;
	m_iCover = -1;
	m_iLastClip = -1;
	m_nSpots = 0;
	m_nHide = 0;
	for ( int i = 0; i < SUSPECTS_MAX_CITIZENS; i++ )
	{
		m_iState[i] = SUS_STANDING;
		m_iSpot[i] = -1;
		m_iHide[i] = -1;
		m_flNextMove[i] = m_flHoldUntil[i] = m_flPanicUntil[i] = m_flMoveStart[i] = m_flPendingBegin[i] = 0.0f;
		m_vecTarget[i] = vec3_origin;
		m_flAimTime[i] = m_flLastAimed[i] = 0.0f;
	}
}

void CLogicHanochSuspects::Spawn( void )
{
	if ( m_iszSpots == NULL_STRING )
		m_iszSpots = AllocPooledString( "spot_*" );
	if ( m_iszHidePrefix == NULL_STRING )
		m_iszHidePrefix = AllocPooledString( "hide_" );
	if ( m_iszThreatWeapon == NULL_STRING )
		m_iszThreatWeapon = AllocPooledString( "weapon_357" );
	if ( GetEntityName() == NULL_STRING )
		SetName( AllocPooledString( "hanoch_suspects" ) );

	m_nCitizens = clamp( m_nCitizens, 1, SUSPECTS_MAX_CITIZENS );
	if ( m_flWaitMax < m_flWaitMin )
		m_flWaitMax = m_flWaitMin;
	if ( m_flPanicMax < m_flPanicMin )
		m_flPanicMax = m_flPanicMin;

	m_bEnabled = !m_bStartDisabled;

	Precache();
	SetThink( &CLogicHanochSuspects::SuspectsThink );
	SetNextThink( gpGlobals->curtime + 0.2f );
}

const char *CLogicHanochSuspects::ModelPool( void )
{
	const char *psz = STRING( m_iszModels );
	return ( psz && psz[0] ) ? psz : s_DefaultModels;
}

void CLogicHanochSuspects::Precache( void )
{
	BaseClass::Precache();

	// Precache every model in the pool, so any of them can be picked.
	CUtlStringList models;
	V_SplitString( ModelPool(), ",", models );
	for ( int i = 0; i < models.Count(); i++ )
	{
		char szModel[MAX_PATH];
		Q_snprintf( szModel, sizeof( szModel ), "models/humans/%s.mdl", models[i] );
		PrecacheModel( szModel );
	}
	UTIL_PrecacheOther( "npc_citizen" );
}

void CLogicHanochSuspects::Activate( void )
{
	BaseClass::Activate();
	CollectSpots();		// also runs after loading a save game
}

//-----------------------------------------------------------------------------
// Find the spot markers. Sorted by name so a save game finds the same indices.
//-----------------------------------------------------------------------------
static int CompareEntNames( CBaseEntity * const *a, CBaseEntity * const *b )
{
	return Q_stricmp( STRING( (*a)->GetEntityName() ), STRING( (*b)->GetEntityName() ) );
}

void CLogicHanochSuspects::CollectSpots( void )
{
	CUtlVector<CBaseEntity *> spots;
	CBaseEntity *pEnt = NULL;
	while ( ( pEnt = gEntList.FindEntityByName( pEnt, STRING( m_iszSpots ) ) ) != NULL )
		spots.AddToTail( pEnt );
	spots.Sort( CompareEntNames );

	m_nSpots = MIN( spots.Count(), SUSPECTS_MAX_SPOTS );
	m_nHide = 0;
	for ( int s = 0; s < m_nSpots; s++ )
	{
		m_vecSpot[s] = spots[s]->GetAbsOrigin();

		// hide spots for this wander spot: "hide_" + its name + anything
		char szHide[256];
		Q_snprintf( szHide, sizeof( szHide ), "%s%s*", STRING( m_iszHidePrefix ), STRING( spots[s]->GetEntityName() ) );
		CUtlVector<CBaseEntity *> hides;
		pEnt = NULL;
		while ( ( pEnt = gEntList.FindEntityByName( pEnt, szHide ) ) != NULL )
			hides.AddToTail( pEnt );
		hides.Sort( CompareEntNames );
		for ( int h = 0; h < hides.Count() && m_nHide < SUSPECTS_MAX_HIDE; h++ )
		{
			m_vecHide[m_nHide] = hides[h]->GetAbsOrigin();
			m_iHideMain[m_nHide] = s;
			m_nHide++;
		}
	}

	if ( m_nSpots < m_nCitizens + 1 )
		Warning( "%s: only %d wander spots for %d citizens. Add more info_targets named %s\n",
			GetDebugName(), m_nSpots, m_nCitizens, STRING( m_iszSpots ) );
	DebugLog( "%d wander spots, %d hide spots\n", m_nSpots, m_nHide );
}

//-----------------------------------------------------------------------------
// Spawn the citizens on random spots with unique random faces.
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::SpawnCitizens( void )
{
	CUtlStringList models;
	V_SplitString( ModelPool(), ",", models );
	if ( models.Count() < m_nCitizens )
		Warning( "%s: the model pool has fewer faces than citizens, some will repeat\n", GetDebugName() );

	// Shuffled order of model and spot indices
	CUtlVector<int> modelOrder, spotOrder;
	for ( int i = 0; i < models.Count(); i++ ) modelOrder.AddToTail( i );
	for ( int i = 0; i < m_nSpots; i++ ) spotOrder.AddToTail( i );
	// Own random stream seeded from the clock, so every run gets new faces and places.
	CUniformRandomStream rng;
	rng.SetSeed( (int)time( NULL ) ^ (int)( Plat_FloatTime() * 1000.0 ) );
	for ( int i = modelOrder.Count() - 1; i > 0; i-- ) V_swap( modelOrder[i], modelOrder[ rng.RandomInt( 0, i ) ] );
	for ( int i = spotOrder.Count() - 1; i > 0; i-- ) V_swap( spotOrder[i], spotOrder[ rng.RandomInt( 0, i ) ] );

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		int n = i + 1;
		Vector vecPos = GetAbsOrigin();
		if ( i < spotOrder.Count() )
		{
			m_iSpot[i] = spotOrder[i];
			vecPos = m_vecSpot[ m_iSpot[i] ];
		}

		CBaseEntity *pEnt = CreateEntityByName( "npc_citizen" );
		if ( !pEnt )
			continue;

		char szBuf[256];
		Q_snprintf( szBuf, sizeof( szBuf ), "citizen_%d", n );
		pEnt->KeyValue( "targetname", szBuf );
		pEnt->KeyValue( "citizentype", "4" );		// Unique: use our model
		if ( models.Count() )
		{
			Q_snprintf( szBuf, sizeof( szBuf ), "models/humans/%s.mdl", models[ modelOrder[ i % models.Count() ] ] );
			pEnt->KeyValue( "model", szBuf );
		}
		Q_snprintf( szBuf, sizeof( szBuf ), "%s:%d", HANOCH_CTX_ID, n );
		pEnt->KeyValue( "ResponseContext", szBuf );
		pEnt->KeyValue( "spawnflags", "1048576" );	// Not commandable
		pEnt->KeyValue( "additionalequipment", "0" );
		// Citizens like Frank, and Mapbase makes NPCs immune to bullets from someone
		// they like unless friendly fire is switched on. Frank must be able to shoot them.
		pEnt->KeyValue( "FriendlyFireOverride", "1" );
		// The scanner fires OnUser1 on whoever it scans: tell us which ID it was.
		Q_snprintf( szBuf, sizeof( szBuf ), "%s,Scanned,%d,0,-1", STRING( GetEntityName() ), n );
		pEnt->KeyValue( "OnUser1", szBuf );

		pEnt->SetAbsOrigin( vecPos );
		pEnt->SetAbsAngles( QAngle( 0, rng.RandomFloat( 0, 360 ), 0 ) );
		DispatchSpawn( pEnt );
		pEnt->Activate();

		m_hNPC[i] = pEnt;
		m_iState[i] = SUS_STANDING;
		m_flNextMove[i] = gpGlobals->curtime + NextWait( i );
		DebugLog( "citizen_%d is %s\n", n, STRING( pEnt->GetModelName() ) );
	}
}

//-----------------------------------------------------------------------------
// Helpers
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::DebugLog( const char *pszFmt, ... )
{
	if ( !hanoch_suspects_debug.GetBool() )
		return;
	char szBuf[512];
	va_list args;
	va_start( args, pszFmt );
	Q_vsnprintf( szBuf, sizeof( szBuf ), pszFmt, args );
	va_end( args );
	Msg( "[suspects %.1f] %s", gpGlobals->curtime, szBuf );
}

CAI_BaseNPC *CLogicHanochSuspects::Npc( int i )
{
	CBaseEntity *pEnt = m_hNPC[i].Get();
	return pEnt ? pEnt->MyNPCPointer() : NULL;
}

bool CLogicHanochSuspects::IsPanicking( int i )
{
	if ( i == m_nSuspect - 1 && m_bSuspectForever )
		return true;
	return gpGlobals->curtime < m_flPanicUntil[i];
}

float CLogicHanochSuspects::NextWait( int i )
{
	if ( IsPanicking( i ) )
		return random->RandomFloat( 0.1f, 0.6f );
	// average of two rolls: lands near the middle more often than at the ends
	return 0.5f * ( random->RandomFloat( m_flWaitMin, m_flWaitMax ) + random->RandomFloat( m_flWaitMin, m_flWaitMax ) );
}

bool CLogicHanochSuspects::SpotTaken( int s, int iExcept )
{
	for ( int j = 0; j < m_nCitizens; j++ )
	{
		if ( j != iExcept && m_iState[j] != SUS_DEAD && m_iSpot[j] == s )
			return true;
	}
	return false;
}

bool CLogicHanochSuspects::HideTaken( int h, int iExcept )
{
	for ( int j = 0; j < m_nCitizens; j++ )
	{
		if ( j != iExcept && m_iState[j] != SUS_DEAD && m_iHide[j] == h )
			return true;
	}
	return false;
}

// Frank is within flRange, looking at the NPC (dot of view and direction above flDot), with a clear line.
bool CLogicHanochSuspects::IsLookingAt( CBasePlayer *pPlayer, CAI_BaseNPC *pNPC, float flRange, float flDot )
{
	Vector vecEye = pPlayer->EyePosition();
	Vector vecTo = pNPC->WorldSpaceCenter() - vecEye;
	float flDist = VectorNormalize( vecTo );
	Vector vecForward;
	pPlayer->EyeVectors( &vecForward );
	if ( flDist > flRange || DotProduct( vecForward, vecTo ) < flDot )
		return false;
	trace_t tr;
	UTIL_TraceLine( vecEye, pNPC->WorldSpaceCenter(), MASK_SHOT, pPlayer, COLLISION_GROUP_NONE, &tr );
	return ( tr.fraction == 1.0f || tr.m_pEnt == pNPC );
}

// Frank's crosshair is on the NPC: either the view line hits him directly, or the view
// is within the cone of his head, chest or middle. Checking several points matters up
// close, where aiming at the face is far off the line to the body's centre.
bool CLogicHanochSuspects::IsAimedAt( CBasePlayer *pPlayer, CAI_BaseNPC *pNPC, float flRange, float flDot )
{
	Vector vecEye = pPlayer->EyePosition();
	Vector vecForward;
	pPlayer->EyeVectors( &vecForward );

	trace_t tr;
	UTIL_TraceLine( vecEye, vecEye + vecForward * flRange, MASK_SHOT, pPlayer, COLLISION_GROUP_NONE, &tr );
	if ( tr.m_pEnt == pNPC )
		return true;

	Vector aPoints[3] = { pNPC->EyePosition(), pNPC->WorldSpaceCenter(), pNPC->BodyTarget( vecEye, false ) };
	for ( int k = 0; k < 3; k++ )
	{
		Vector vecTo = aPoints[k] - vecEye;
		float flDist = VectorNormalize( vecTo );
		if ( flDist > flRange || DotProduct( vecForward, vecTo ) < flDot )
			continue;
		UTIL_TraceLine( vecEye, aPoints[k], MASK_SHOT, pPlayer, COLLISION_GROUP_NONE, &tr );
		if ( tr.fraction == 1.0f || tr.m_pEnt == pNPC )
			return true;
	}
	return false;
}

// The floor under a spot marker. Spots sit a little above the floor in Hammer; if the
// script aims at a point in the air, the NPC hops up to it and drops, which looks like a bob.
Vector CLogicHanochSuspects::GroundPos( const Vector &vecPos )
{
	trace_t tr;
	UTIL_TraceLine( vecPos + Vector( 0, 0, 16 ), vecPos - Vector( 0, 0, 64 ), MASK_NPCSOLID_BRUSHONLY, NULL, COLLISION_GROUP_NONE, &tr );
	return ( tr.fraction < 1.0f && !tr.startsolid ) ? tr.endpos : vecPos;
}

float CLogicHanochSuspects::YawTo( const Vector &from, const Vector &to )
{
	Vector d = to - from;
	return RAD2DEG( atan2( d.y, d.x ) );
}

static float DistPointSeg2D( const Vector &p, const Vector &a, const Vector &b )
{
	float abx = b.x - a.x, aby = b.y - a.y;
	float apx = p.x - a.x, apy = p.y - a.y;
	float flLen2 = abx * abx + aby * aby;
	float t = ( flLen2 > 0.0f ) ? clamp( ( apx * abx + apy * aby ) / flLen2, 0.0f, 1.0f ) : 0.0f;
	float dx = apx - abx * t, dy = apy - aby * t;
	return sqrtf( dx * dx + dy * dy );
}

static float Cross2D( const Vector &o, const Vector &a, const Vector &b )
{
	return ( a.x - o.x ) * ( b.y - o.y ) - ( a.y - o.y ) * ( b.x - o.x );
}

static float DistSegSeg2D( const Vector &a, const Vector &b, const Vector &c, const Vector &d )
{
	float d1 = Cross2D( c, d, a ), d2 = Cross2D( c, d, b );
	float d3 = Cross2D( a, b, c ), d4 = Cross2D( a, b, d );
	if ( ( ( d1 > 0 && d2 < 0 ) || ( d1 < 0 && d2 > 0 ) ) && ( ( d3 > 0 && d4 < 0 ) || ( d3 < 0 && d4 > 0 ) ) )
		return 0.0f;	// they cross
	float fl = DistPointSeg2D( a, c, d );
	fl = MIN( fl, DistPointSeg2D( b, c, d ) );
	fl = MIN( fl, DistPointSeg2D( c, a, b ) );
	fl = MIN( fl, DistPointSeg2D( d, a, b ) );
	return fl;
}

// Would walking straight from where citizen i stands to vecTo bump into anyone?
// Checks other citizens where they stand, and the routes of those already walking.
bool CLogicHanochSuspects::PathClear( int i, const Vector &vecTo )
{
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC )
		return true;
	Vector vecFrom = pNPC->GetAbsOrigin();
	for ( int j = 0; j < m_nCitizens; j++ )
	{
		if ( j == i || m_iState[j] == SUS_DEAD )
			continue;
		CAI_BaseNPC *pOther = Npc( j );
		if ( !pOther )
			continue;
		Vector vecOther = pOther->GetAbsOrigin();
		if ( DistPointSeg2D( vecOther, vecFrom, vecTo ) < SUSPECTS_PATH_CLEAR )
			return false;
		bool bWalking = ( m_iState[j] == SUS_MOVING || m_iState[j] == SUS_HIDE_MOVE );
		if ( bWalking && DistSegSeg2D( vecFrom, vecTo, vecOther, m_vecTarget[j] ) < SUSPECTS_PATH_CLEAR )
			return false;
	}
	return true;
}

// A free wander spot. bFarFromPlayer prefers spots away from Frank (panic);
// bFarthest takes THE farthest free spot (retreat).
int CLogicHanochSuspects::PickWanderSpot( int i, bool bFarFromPlayer, bool bFarthest )
{
	CBasePlayer *pPlayer = Player();
	Vector vecPlayer = pPlayer ? pPlayer->GetAbsOrigin() : vec3_origin;

	// Two passes: first only spots with a clear route, then any free spot.
	for ( int nPass = 0; nPass < 2; nPass++ )
	{
		CUtlVector<int> aFree, aFar;
		int iBest = -1;
		float flBest = -1.0f;
		for ( int s = 0; s < m_nSpots; s++ )
		{
			if ( s == m_iSpot[i] || SpotTaken( s, i ) )
				continue;
			if ( nPass == 0 && !PathClear( i, m_vecSpot[s] ) )
				continue;
			float flDist = ( m_vecSpot[s] - vecPlayer ).Length2D();
			aFree.AddToTail( s );
			if ( flDist > 320.0f )
				aFar.AddToTail( s );
			if ( flDist > flBest )
			{
				flBest = flDist;
				iBest = s;
			}
		}
		if ( !aFree.Count() )
			continue;	// nothing with a clear route: try again without that rule
		if ( bFarthest )
			return iBest;
		if ( bFarFromPlayer && pPlayer && aFar.Count() )
			return aFar[ random->RandomInt( 0, aFar.Count() - 1 ) ];
		return aFree[ random->RandomInt( 0, aFree.Count() - 1 ) ];
	}
	return -1;
}

// The citizen (not iExcept) standing still on wander spot s, or -1.
int CLogicHanochSuspects::CoverAt( int s, int iExcept )
{
	for ( int j = 0; j < m_nCitizens; j++ )
	{
		if ( j == iExcept || m_iSpot[j] != s || m_iState[j] != SUS_STANDING || m_flPendingBegin[j] != 0.0f )
			continue;
		CAI_BaseNPC *pNPC = Npc( j );
		if ( pNPC && pNPC->IsAlive() && ( pNPC->GetAbsOrigin() - m_vecSpot[s] ).Length2D() < 48.0f )
			return j;
	}
	return -1;
}

// How well hide spot h is hidden from vecPlayer by its wander spot: 1 = perfectly behind it.
float CLogicHanochSuspects::HideDot( int h, const Vector &vecPlayer )
{
	Vector vecMain = m_vecSpot[ m_iHideMain[h] ];
	Vector toCover = vecMain - vecPlayer;
	Vector behind = m_vecHide[h] - vecMain;
	toCover.z = behind.z = 0;
	if ( toCover.NormalizeInPlace() < 1.0f || behind.NormalizeInPlace() < 1.0f )
		return -1.0f;
	return DotProduct( toCover, behind );
}

// Nearest free hide spot that has a citizen standing in front of it, facing Frank.
int CLogicHanochSuspects::FindHideSpot( int iSuspect, float flMinDot )
{
	CBasePlayer *pPlayer = Player();
	CAI_BaseNPC *pSuspect = Npc( iSuspect );
	if ( !pPlayer || !pSuspect )
		return -1;

	int iBest = -1;
	float flBest = FLT_MAX;
	for ( int h = 0; h < m_nHide; h++ )
	{
		if ( HideTaken( h, iSuspect ) || CoverAt( m_iHideMain[h], iSuspect ) < 0 )
			continue;
		if ( HideDot( h, pPlayer->GetAbsOrigin() ) < flMinDot )
			continue;
		float flDist = ( m_vecHide[h] - pSuspect->GetAbsOrigin() ).Length2D();
		if ( !PathClear( iSuspect, m_vecHide[h] ) )
			flDist += 512.0f;	// prefer a route that doesn't run through people
		if ( flDist < flBest )
		{
			flBest = flDist;
			iBest = h;
		}
	}
	return iBest;
}

//-----------------------------------------------------------------------------
// Movement: each move gets a fresh scripted_sequence (the old one is removed,
// which cancels it). It starts a moment later so the NPC can leave the old one.
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::MoveTo( int i, const Vector &vecPos, float flYaw, bool bRun )
{
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC )
		return;

	bool bWasScripted = ( m_hSS[i].Get() != NULL ) || ( pNPC->m_hCine.Get() != NULL );
	if ( m_hSS[i].Get() )
		UTIL_Remove( m_hSS[i].Get() );
	m_hSS[i] = NULL;

	CBaseEntity *pSS = CreateEntityByName( "scripted_sequence" );
	if ( !pSS )
		return;

	char szBuf[64];
	Q_snprintf( szBuf, sizeof( szBuf ), "%s_ss_%d", STRING( GetEntityName() ), i + 1 );
	pSS->KeyValue( "targetname", szBuf );		// named, so it waits for BeginSequence
	pSS->KeyValue( "m_iszEntity", STRING( pNPC->GetEntityName() ) );
	pSS->KeyValue( "m_fMoveTo", bRun ? "2" : "1" );	// 1 walk, 2 run
	pSS->KeyValue( "m_flRadius", "0" );
	Q_snprintf( szBuf, sizeof( szBuf ), "%d", SUSPECTS_SS_MOVEFLAGS );
	pSS->KeyValue( "spawnflags", szBuf );
	Vector vecGround = GroundPos( vecPos );
	pSS->SetAbsOrigin( vecGround );
	pSS->SetAbsAngles( QAngle( 0, flYaw, 0 ) );
	DispatchSpawn( pSS );
	pSS->Activate();

	m_hSS[i] = pSS;
	m_vecTarget[i] = vecPos;
	m_flPendingBegin[i] = gpGlobals->curtime + ( bWasScripted ? 0.25f : 0.05f );
	m_flMoveStart[i] = m_flPendingBegin[i];
}

void CLogicHanochSuspects::StartPendingScript( int i )
{
	m_flPendingBegin[i] = 0.0f;
	CBaseEntity *pSS = m_hSS[i].Get();
	if ( !pSS )
		return;
	variant_t emptyVariant;
	pSS->AcceptInput( "BeginSequence", this, this, emptyVariant, 0 );
}

// Stop where they are.
void CLogicHanochSuspects::StopMoving( int i )
{
	if ( m_hSS[i].Get() )
		UTIL_Remove( m_hSS[i].Get() );
	m_hSS[i] = NULL;
	m_flPendingBegin[i] = 0.0f;

	// Stopped between spots: let go of the spot they were heading to.
	CAI_BaseNPC *pNPC = Npc( i );
	if ( m_iSpot[i] >= 0 && ( !pNPC || ( pNPC->GetAbsOrigin() - m_vecSpot[ m_iSpot[i] ] ).Length2D() > 48.0f ) )
		m_iSpot[i] = -1;
	if ( m_iState[i] == SUS_MOVING || m_iState[i] == SUS_HIDE_MOVE )
		m_iState[i] = SUS_STANDING;
}

void CLogicHanochSuspects::ReleaseSpots( int i )
{
	m_iSpot[i] = -1;
	m_iHide[i] = -1;
}

//-----------------------------------------------------------------------------
// The suspect is being pushed: hide, retreat, or break.
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::ForceSuspect( void )
{
	int s = m_nSuspect - 1;
	CBasePlayer *pPlayer = Player();
	CAI_BaseNPC *pNPC = Npc( s );
	if ( !pPlayer || !pNPC )
		return;

	CBaseCombatWeapon *pWeapon = pPlayer->GetActiveWeapon();
	bool bArmed = pWeapon && FClassnameIs( pWeapon, STRING( m_iszThreatWeapon ) );

	if ( m_nHideCount >= m_nHidesBeforeCower )
	{
		DebugLog( "suspect breaks after %d forced moves\n", m_nHideCount );
		Cower();
		return;
	}

	int h = FindHideSpot( s, 0.5f );
	if ( h < 0 )
	{
		if ( bArmed )
		{
			DebugLog( "suspect has nowhere to hide and Frank is armed\n" );
			Cower();
			return;
		}
		int spot = PickWanderSpot( s, true, true );
		DebugLog( "suspect has nowhere to hide, retreats to spot %d\n", spot );
		if ( spot >= 0 )
		{
			m_nHideCount++;		// running off counts as a forced move too
			StopMoving( s );
			ReleaseSpots( s );
			m_iSpot[s] = spot;
			m_iState[s] = SUS_MOVING;
			MoveTo( s, m_vecSpot[spot], YawTo( m_vecSpot[spot], pPlayer->GetAbsOrigin() ), true );
		}
		return;
	}

	m_nHideCount++;
	StopMoving( s );
	ReleaseSpots( s );
	m_iHide[s] = h;
	m_iState[s] = SUS_HIDE_MOVE;

	// The citizen in front of the hide spot holds still while he hides there.
	m_iCover = CoverAt( m_iHideMain[h], s );
	if ( m_iCover >= 0 )
		m_flHoldUntil[m_iCover] = MAX( m_flHoldUntil[m_iCover], gpGlobals->curtime + m_flCoverHold + 3.0f );

	// Face the cover (and so, away from Frank)
	MoveTo( s, m_vecHide[h], YawTo( m_vecHide[h], m_vecSpot[ m_iHideMain[h] ] ), true );
	m_OnSuspectHid.FireOutput( pPlayer, this );
	DebugLog( "suspect hides at hide spot %d behind citizen_%d (forced move %d)\n", h, m_iCover + 1, m_nHideCount );
}

static const char *FirstSequence( CAI_BaseNPC *pNPC, const char **ppszNames )
{
	for ( ; *ppszNames; ppszNames++ )
	{
		if ( pNPC->LookupSequence( *ppszNames ) >= 0 )
			return *ppszNames;
	}
	return NULL;
}

void CLogicHanochSuspects::Cower( void )
{
	CowerCitizen( m_nSuspect - 1 );
}

// Any citizen drops into a cower and stays there (innocents get up again in UpdateAim).
void CLogicHanochSuspects::CowerCitizen( int s )
{
	CAI_BaseNPC *pNPC = Npc( s );
	CBasePlayer *pPlayer = Player();
	if ( !pNPC || m_iState[s] == SUS_DEAD || m_iState[s] == SUS_COWER )
		return;
	bool bSuspect = ( s == m_nSuspect - 1 );

	StopMoving( s );
	ReleaseSpots( s );
	m_iState[s] = SUS_COWER;
	m_flLastAimed[s] = gpGlobals->curtime;
	if ( bSuspect && m_iCover >= 0 )
		m_flHoldUntil[m_iCover] = 0.0f;
	if ( bSuspect || s == m_iCover )
		m_iCover = -1;

	// "cower" / "cower_Idle" exist on the HL2 male and female citizen animations.
	static const char *s_Play[] = { "cower", "Fear_Reaction", NULL };
	static const char *s_Idle[] = { "cower_Idle", "Fear_Reaction_Idle", "crouchidlehide", NULL };
	const char *pszPlay = FirstSequence( pNPC, s_Play );
	const char *pszIdle = FirstSequence( pNPC, s_Idle );

	CBaseEntity *pSS = CreateEntityByName( "scripted_sequence" );
	if ( pSS )
	{
		char szBuf[64];
		Q_snprintf( szBuf, sizeof( szBuf ), "%s_cower_%d", STRING( GetEntityName() ), s + 1 );
		pSS->KeyValue( "targetname", szBuf );
		pSS->KeyValue( "m_iszEntity", STRING( pNPC->GetEntityName() ) );
		pSS->KeyValue( "m_iszPlay", pszPlay ? pszPlay : "" );
		pSS->KeyValue( "m_iszPostIdle", pszIdle ? pszIdle : "" );
		pSS->KeyValue( "m_fMoveTo", "5" );		// don't move, turn to face
		pSS->KeyValue( "m_flRadius", "0" );
		Q_snprintf( szBuf, sizeof( szBuf ), "%d", SUSPECTS_SS_COWERFLAGS );
		pSS->KeyValue( "spawnflags", szBuf );
		pSS->SetAbsOrigin( pNPC->GetAbsOrigin() );
		float flYaw = pPlayer ? YawTo( pNPC->GetAbsOrigin(), pPlayer->GetAbsOrigin() ) : pNPC->GetAbsAngles().y;
		pSS->SetAbsAngles( QAngle( 0, flYaw, 0 ) );
		DispatchSpawn( pSS );
		pSS->Activate();
		m_hSS[s] = pSS;
		m_flPendingBegin[s] = gpGlobals->curtime + 0.25f;
	}

	DebugLog( "citizen_%d cowers (play '%s', idle '%s')\n", s + 1, pszPlay ? pszPlay : "-", pszIdle ? pszIdle : "-" );
	if ( bSuspect )
		m_OnSuspectCowered.FireOutput( pPlayer, this );
}

//-----------------------------------------------------------------------------
// Guns are scary. Track how long the threat weapon has been on each citizen.
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::UpdateAim( void )
{
	CBasePlayer *pPlayer = Player();
	if ( !pPlayer )
		return;
	CBaseCombatWeapon *pWeapon = pPlayer->GetActiveWeapon();
	bool bArmed = pWeapon && FClassnameIs( pWeapon, STRING( m_iszThreatWeapon ) );

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		if ( i == m_nBrave - 1 || m_iState[i] == SUS_DEAD )
			continue;
		CAI_BaseNPC *pNPC = Npc( i );
		if ( !pNPC )
			continue;

		// HL2 lowers the weapon whenever the crosshair is on someone the player "likes",
		// and citizens are player allies. Frank isn't anyone's buddy: make him neutral
		// to them so the revolver stays up and actually points at people.
		if ( pPlayer->IRelationType( pNPC ) == D_LI )
			pPlayer->AddEntityRelationship( pNPC, D_NU, 0 );

		bool bAimed = bArmed && IsAimedAt( pPlayer, pNPC, m_flLookRange, 0.97f );
		if ( bAimed )
		{
			m_flAimTime[i] += SUSPECTS_THINK;
			m_flLastAimed[i] = gpGlobals->curtime;
		}
		else
		{
			// Drain rather than reset, so a shaky aim for a moment doesn't start over.
			m_flAimTime[i] = MAX( 0.0f, m_flAimTime[i] - 2.0f * SUSPECTS_THINK );
		}
		if ( bAimed && hanoch_suspects_debug.GetInt() > 1 )
			DebugLog( "gun on citizen_%d: %.1f s\n", i + 1, m_flAimTime[i] );

		bool bSuspect = ( i == m_nSuspect - 1 );
		if ( m_iState[i] != SUS_COWER )
		{
			if ( m_flAimTime[i] >= m_flAimCower )
			{
				DebugLog( "citizen_%d had a gun on them for %.1f s\n", i + 1, m_flAimTime[i] );
				m_flAimTime[i] = 0.0f;
				CowerCitizen( i );
			}
		}
		else if ( bSuspect )
		{
			// the confession is handled in UpdateSuspect
		}
		else if ( gpGlobals->curtime - m_flLastAimed[i] > m_flCowerRecover && m_flPendingBegin[i] == 0.0f )
		{
			// Innocent: nobody's pointing a gun any more, get back up.
			if ( m_hSS[i].Get() )
				UTIL_Remove( m_hSS[i].Get() );
			m_hSS[i] = NULL;
			m_iState[i] = SUS_STANDING;
			m_flNextMove[i] = gpGlobals->curtime + random->RandomFloat( 1.0f, 3.0f );
			DebugLog( "citizen_%d gets back up\n", i + 1 );
		}
	}
}

//-----------------------------------------------------------------------------
// Inputs
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::InputScanned( inputdata_t &inputdata )
{
	int i = inputdata.value.Int() - 1;
	if ( i < 0 || i >= m_nCitizens )
		return;

	if ( i == m_nSuspect - 1 && !m_bSuspectScanned )
	{
		m_bSuspectScanned = true;
		m_flNextForce = gpGlobals->curtime + m_flLookGrace;	// a moment before he starts dodging
		m_OnSuspectScanned.FireOutput( inputdata.pActivator, this );
		DebugLog( "suspect scanned\n" );
	}

	// Being scanned stops you for a few seconds (unless you're hiding or broken).
	if ( m_iState[i] == SUS_STANDING || m_iState[i] == SUS_MOVING )
	{
		StopMoving( i );
		m_flNextMove[i] = MAX( m_flNextMove[i], gpGlobals->curtime + m_flScanPause );
		DebugLog( "citizen_%d paused by scan\n", i + 1 );
	}
}

void CLogicHanochSuspects::InputEnable( inputdata_t &inputdata )
{
	if ( m_bEnabled )
		return;
	m_bEnabled = true;
	// Don't all set off at the same moment
	for ( int i = 0; i < m_nCitizens; i++ )
		m_flNextMove[i] = gpGlobals->curtime + random->RandomFloat( 0.5f, m_flWaitMin );
}

void CLogicHanochSuspects::InputDisable( inputdata_t &inputdata )
{
	m_bEnabled = false;
}

//-----------------------------------------------------------------------------
// Think
//-----------------------------------------------------------------------------
void CLogicHanochSuspects::SuspectsThink( void )
{
	SetNextThink( gpGlobals->curtime + SUSPECTS_THINK );

	if ( !m_bSpawned )
	{
		if ( !m_nSpots )
			CollectSpots();
		SpawnCitizens();
		m_bSpawned = true;
		return;
	}

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		if ( m_flPendingBegin[i] != 0.0f && gpGlobals->curtime >= m_flPendingBegin[i] )
			StartPendingScript( i );
	}

	CheckDeaths();
	CheckShots();

	if ( !m_bEnabled )
		return;

	UpdateAim();
	UpdateSuspect();
	for ( int i = 0; i < m_nCitizens; i++ )
		UpdateCitizen( i );
}

void CLogicHanochSuspects::CheckDeaths( void )
{
	for ( int i = 0; i < m_nCitizens; i++ )
	{
		if ( m_iState[i] == SUS_DEAD )
			continue;
		CAI_BaseNPC *pNPC = Npc( i );
		if ( pNPC && pNPC->IsAlive() )
			continue;

		m_iState[i] = SUS_DEAD;
		ReleaseSpots( i );
		if ( m_hSS[i].Get() )
			UTIL_Remove( m_hSS[i].Get() );
		m_hSS[i] = NULL;
		m_flPendingBegin[i] = 0.0f;
		if ( i == m_iCover )
			m_iCover = -1;

		if ( i == m_nSuspect - 1 )
		{
			DebugLog( "suspect killed\n" );
			m_OnSuspectKilled.FireOutput( Player(), this );
		}
		else
		{
			DebugLog( "innocent citizen_%d killed\n", i + 1 );
			m_OnInnocentKilled.FireOutput( Player(), this );
		}
	}
}

// A shot = the active weapon's clip went down since the last think.
void CLogicHanochSuspects::CheckShots( void )
{
	CBasePlayer *pPlayer = Player();
	CBaseCombatWeapon *pWeapon = pPlayer ? pPlayer->GetActiveWeapon() : NULL;
	bool bShot = pWeapon && pWeapon == m_hLastWeapon.Get() && pWeapon->UsesClipsForAmmo1()
		&& m_iLastClip >= 0 && pWeapon->Clip1() < m_iLastClip;
	m_hLastWeapon = pWeapon;
	m_iLastClip = ( pWeapon && pWeapon->UsesClipsForAmmo1() ) ? pWeapon->Clip1() : -1;
	if ( !bShot )
		return;

	m_OnShotFired.FireOutput( pPlayer, this );
	if ( !m_bEnabled )
		return;

	DebugLog( "shot fired: panic\n" );
	for ( int i = 0; i < m_nCitizens; i++ )
	{
		if ( i == m_nBrave - 1 || m_iState[i] == SUS_DEAD || m_iState[i] == SUS_COWER )
			continue;

		m_flPanicUntil[i] = MAX( m_flPanicUntil[i], gpGlobals->curtime + random->RandomFloat( m_flPanicMin, m_flPanicMax ) );
		m_flHoldUntil[i] = 0.0f;
		if ( i == m_nSuspect - 1 )
		{
			m_bSuspectForever = true;
			if ( m_iState[i] == SUS_HIDING || m_iState[i] == SUS_HIDE_MOVE )
			{
				StopMoving( i );
				ReleaseSpots( i );
				m_iState[i] = SUS_STANDING;
			}
		}

		if ( m_iState[i] == SUS_MOVING && m_iSpot[i] >= 0 )
			MoveTo( i, m_vecTarget[i], random->RandomFloat( 0, 360 ), true );	// walk -> run
		else if ( m_iState[i] == SUS_STANDING )
			m_flNextMove[i] = gpGlobals->curtime + random->RandomFloat( 0.0f, 0.4f );
	}
	m_iCover = -1;
}

// Look trigger and hide upkeep for the suspect.
void CLogicHanochSuspects::UpdateSuspect( void )
{
	int s = m_nSuspect - 1;
	if ( s < 0 || s >= m_nCitizens || m_iState[s] == SUS_DEAD )
		return;

	CBasePlayer *pPlayer = Player();
	CAI_BaseNPC *pNPC = Npc( s );
	if ( !pPlayer || !pNPC )
		return;

	if ( m_iState[s] == SUS_COWER )
	{
		// He talks after Frank keeps him under pressure for "aimconfess" seconds:
		// looking at him from up close, or holding the revolver on him from anywhere.
		CBaseCombatWeapon *pWeapon = pPlayer->GetActiveWeapon();
		bool bArmed = pWeapon && FClassnameIs( pWeapon, STRING( m_iszThreatWeapon ) );
		bool bPressed = IsAimedAt( pPlayer, pNPC, bArmed ? m_flLookRange : m_flConfrontRange, 0.9f );
		m_flConfessTime = bPressed ? m_flConfessTime + SUSPECTS_THINK : MAX( 0.0f, m_flConfessTime - 2.0f * SUSPECTS_THINK );
		if ( !m_bConfessed && m_flConfessTime >= m_flAimConfess )
		{
			m_bConfessed = true;
			DebugLog( "suspect confronted: confesses\n" );
			m_OnConfession.FireOutput( pPlayer, this );
		}
		return;
	}

	if ( !m_bSuspectScanned )
		return;		// he only dodges Frank's gaze once he knows he's been scanned

	// Is Frank looking straight at him, and can he actually see him?
	bool bLookedAt = ( m_iState[s] != SUS_HIDE_MOVE && gpGlobals->curtime >= m_flNextForce
		&& IsLookingAt( pPlayer, pNPC, m_flLookRange, 0.96f ) );

	if ( bLookedAt )
	{
		m_flNextForce = gpGlobals->curtime + SUSPECTS_RECHECK;
		ForceSuspect();
		return;
	}

	if ( m_iState[s] == SUS_HIDING )
	{
		if ( gpGlobals->curtime >= m_flHideUntil )
		{
			// Done hiding, back to normal
			ReleaseSpots( s );
			m_iState[s] = SUS_STANDING;
			m_flNextMove[s] = gpGlobals->curtime + random->RandomFloat( 0.5f, 1.5f );
			m_iCover = -1;
			DebugLog( "suspect stops hiding\n" );
		}
		else if ( gpGlobals->curtime >= m_flNextRecheck )
		{
			m_flNextRecheck = gpGlobals->curtime + SUSPECTS_RECHECK;
			int h = m_iHide[s];
			bool bCoverGone = ( h < 0 ) || ( CoverAt( m_iHideMain[h], s ) < 0 );
			bool bExposed = ( h >= 0 ) && ( HideDot( h, pPlayer->GetAbsOrigin() ) < 0.2f );
			if ( bCoverGone || bExposed )
			{
				DebugLog( "suspect exposed (cover gone %d), moves\n", bCoverGone );
				m_flNextForce = gpGlobals->curtime + SUSPECTS_RECHECK;
				ForceSuspect();
			}
		}
	}
}

void CLogicHanochSuspects::UpdateCitizen( int i )
{
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC || m_iState[i] == SUS_DEAD || m_iState[i] == SUS_COWER )
		return;
	if ( m_flPendingBegin[i] != 0.0f )
		return;		// a move is about to start

	bool bScripted = ( pNPC->m_hCine.Get() != NULL );

	switch ( m_iState[i] )
	{
	case SUS_MOVING:
	case SUS_HIDE_MOVE:
		{
			float flSince = gpGlobals->curtime - m_flMoveStart[i];
			if ( flSince < 0.5f )
				break;
			if ( bScripted && flSince < SUSPECTS_STUCK_TIME )
				break;	// still on the way

			bool bArrived = ( pNPC->GetAbsOrigin() - m_vecTarget[i] ).Length2D() < 40.0f;
			if ( m_hSS[i].Get() )
				UTIL_Remove( m_hSS[i].Get() );
			m_hSS[i] = NULL;

			if ( m_iState[i] == SUS_HIDE_MOVE )
			{
				if ( bArrived )
				{
					m_iState[i] = SUS_HIDING;
					m_flHideUntil = gpGlobals->curtime + m_flCoverHold;
					m_flNextRecheck = gpGlobals->curtime + SUSPECTS_RECHECK;
				}
				else
				{
					ReleaseSpots( i );
					m_iState[i] = SUS_STANDING;
					m_flNextMove[i] = gpGlobals->curtime + 0.5f;
				}
				break;
			}

			m_iState[i] = SUS_STANDING;
			if ( !bArrived )
				m_iSpot[i] = -1;	// didn't make it (blocked or stuck): stand where we are
			m_flNextMove[i] = gpGlobals->curtime + NextWait( i );
		}
		break;

	case SUS_STANDING:
		if ( gpGlobals->curtime < m_flNextMove[i] || gpGlobals->curtime < m_flHoldUntil[i] )
			break;
		{
			bool bPanic = IsPanicking( i );
			int spot = PickWanderSpot( i, bPanic, false );
			if ( spot < 0 )
			{
				m_flNextMove[i] = gpGlobals->curtime + 1.0f;
				break;
			}
			m_iSpot[i] = spot;
			m_iState[i] = SUS_MOVING;
			// Face roughly into the room when they get there
			float flYaw = YawTo( m_vecSpot[spot], GetAbsOrigin() ) + random->RandomFloat( -60.0f, 60.0f );
			MoveTo( i, m_vecSpot[spot], flYaw, bPanic );
		}
		break;

	default:
		break;
	}
}
