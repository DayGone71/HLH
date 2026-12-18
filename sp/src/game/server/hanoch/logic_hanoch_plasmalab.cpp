//=============================================================================
//
// Hanoch - logic_hanoch_plasmalab
//
// Runs puzzle room 2, "The Operator": three citizens wait behind an energy
// gate. Frank stamps ONE of them, who walks through the gate into the control
// room and works the two unlabeled buttons of a combine energy ball line.
// What happens depends on who got the permit:
//
//   technician   opens the catcher, then fires. The ball is caught. Solved.
//   reckless     fires straight away with the catcher closed, then opens it.
//                Too late: the ball rebounds into the scientist. Game over.
//   nervous      walks from button to button, panics and cowers at the
//                console. Frank has to walk in and revoke the permit.
//
// Revoking a permit (stamp the operator again) sends them back to their
// waiting spot, unless the ball is already flying. Only one operator at a time.
// Which button fires and which one opens the catcher is random every run.
//
// Map setup (all names are keyvalues, these are the defaults):
//   info_target   wait_1 .. wait_N     where the citizens stand (angles = facing)
//   info_target   console_spot         where the operator stands first
//   info_target   press_spot_1 / _2    where they stand to press button 1 / 2 (angles = facing)
//   func_button   lab_button_1 / _2    the buttons. Start them LOCKED: Frank can't use them.
//                                      The controller unlocks, presses and relocks them.
//   info_target   ball_catch           inside the catcher, behind its shutter
//   point_combine_ball_launcher  ball_launcher   aimed at the catcher, ballcount 0
//   npc_citizen   scientist            any killable NPC (not npc_kleiner: vital allies ignore balls)
//
// Wire these outputs in Hammer:
//   OnLaunch          -> ball_launcher LaunchBall
//   OnCatcherOpen     -> the shutter door Open       OnCatcherClose -> Close
//   OnBallCaught      the puzzle is solved
//   OnScientistKilled game over
//   OnCitizenKilled   game over
//   OnCower           the nervous citizen broke down
//
// Dialogue: the controller fires Display on game_text entities by name, if
// the map has them (txt_permit_2, txt_arrive_3, ...). Delete or rename one to
// silence that line. The list is in the FGD and the Hammer walkthrough.
//
// Scanner data: each citizen gets ResponseContext
//   "citizenid:N,occupation:<occN>,status:<statusN>"  (underscores show as spaces)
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

#define LAB_MAX_CITIZENS	4
#define LAB_THINK			0.1f
#define LAB_STUCK_TIME		20.0f
#define LAB_CATCH_RADIUS	48.0f
#define LAB_HIT_RADIUS		40.0f
#define LAB_BALL_TIMEOUT	2.0f

#define LAB_SS_MOVEFLAGS	( SF_SCRIPT_NOINTERRUPT | SF_SCRIPT_DONT_TELEPORT_AT_END )
#define LAB_SS_COWERFLAGS	( SF_SCRIPT_NOINTERRUPT | SF_SCRIPT_DONT_TELEPORT_AT_END | SF_SCRIPT_LOOP_IN_POST_IDLE )

static const char *s_LabModels =
	"group01/male_01,group01/male_02,group01/male_03,group01/male_04,group01/male_05,"
	"group01/male_06,group01/male_07,group01/male_08,group01/male_09,group01/female_01,"
	"group01/female_02,group01/female_03,group01/female_04,group01/female_06,group01/female_07";

ConVar hanoch_lab_debug( "hanoch_lab_debug", "0", FCVAR_NONE, "1 = print what the plasma lab controller decides to the console." );

enum LabRole_t
{
	ROLE_NONE = 0,
	ROLE_NERVOUS,
	ROLE_RECKLESS,
	ROLE_TECHNICIAN,
};

enum LabState_t
{
	OP_WAITING = 0,		// at their waiting spot
	OP_WALK_IN,			// permit granted, walking to the console
	OP_CONSOLE,			// at the console, running their role
	OP_COWER,			// nervous: broke down
	OP_WALK_OUT,		// permit revoked, walking back
	OP_DONE,			// finished, stays put
	OP_DEAD,
};

class CLogicHanochPlasmaLab : public CLogicalEntity
{
	DECLARE_CLASS( CLogicHanochPlasmaLab, CLogicalEntity );
	DECLARE_DATADESC();
public:
	CLogicHanochPlasmaLab();

	void	Spawn( void );
	void	Precache( void );
	void	Activate( void );
	void	LabThink( void );

	void	InputPermit( inputdata_t &inputdata );
	void	InputRevoke( inputdata_t &inputdata );

private:
	// setup
	void	CollectSpots( void );
	void	SpawnCitizens( void );
	CBaseEntity *FindNamed( string_t iszName );

	// helpers
	CAI_BaseNPC *Npc( int i );
	CBasePlayer *Player( void ) { return UTIL_GetLocalPlayer(); }
	int		Role( int i );
	void	Say( const char *pszFmt, ... );
	void	SetCtx( int i, const char *pszKey, const char *pszValue );
	void	DebugLog( const char *pszFmt, ... );
	int		FireButton( void ) { return m_iFireButton; }
	int		CatchButton( void ) { return 1 - m_iFireButton; }

	// movement
	void	GoTo( int i, const Vector &vecPos, float flYaw, bool bRun, const char *pszPlay );
	void	GoPress( int i, int iButton, bool bPress );
	void	StopScript( int i );
	void	StartPendingScript( int i );
	void	UpdateMove( int i );
	void	Cower( int i );

	// puzzle
	void	PressButton( int i, int iButton );
	void	SetCatcher( bool bOpen );
	void	WalkOut( int i );
	void	RunConsole( int i );
	void	UpdateBall( void );
	void	KillScientist( CBaseEntity *pBall );
	void	CheckDeaths( void );

	// --- keyvalues ---
	string_t	m_iszModels;
	string_t	m_iszWaitPrefix;
	string_t	m_iszConsoleSpot;
	string_t	m_iszPressSpot1, m_iszPressSpot2;
	string_t	m_iszButton1, m_iszButton2;
	string_t	m_iszScientist;
	string_t	m_iszCatchPoint;
	string_t	m_iszLauncher;
	string_t	m_iszOcc1, m_iszOcc2, m_iszOcc3, m_iszOcc4;
	string_t	m_iszStatus1, m_iszStatus2, m_iszStatus3, m_iszStatus4;
	string_t	&PressSpotName( int b ) { return b ? m_iszPressSpot2 : m_iszPressSpot1; }
	string_t	&ButtonName( int b ) { return b ? m_iszButton2 : m_iszButton1; }
	string_t	&Occ( int i ) { string_t *a[] = { &m_iszOcc1, &m_iszOcc2, &m_iszOcc3, &m_iszOcc4 }; return *a[i]; }
	string_t	&Status( int i ) { string_t *a[] = { &m_iszStatus1, &m_iszStatus2, &m_iszStatus3, &m_iszStatus4 }; return *a[i]; }
	int		m_nCitizens;
	int		m_nTechnician;
	int		m_nReckless;
	int		m_nNervous;
	float	m_flStressTime;
	bool	m_bRandomButtons;
	float	m_flBallSpeed;

	// --- saved state ---
	bool	m_bSpawned;
	EHANDLE	m_hNPC[LAB_MAX_CITIZENS];
	EHANDLE	m_hSS[LAB_MAX_CITIZENS];
	int		m_iState[LAB_MAX_CITIZENS];
	int		m_iWait[LAB_MAX_CITIZENS];		// which wait spot is theirs
	int		m_iStep[LAB_MAX_CITIZENS];
	float	m_flNextStep[LAB_MAX_CITIZENS];
	bool	m_bMoving[LAB_MAX_CITIZENS];
	float	m_flMoveStart[LAB_MAX_CITIZENS];
	float	m_flPendingBegin[LAB_MAX_CITIZENS];
	int		m_iPressOnArrive[LAB_MAX_CITIZENS];	// button index + 1, 0 = none
	Vector	m_vecTarget[LAB_MAX_CITIZENS];

	int		m_iOperator;		// citizen index with the permit, -1 none
	int		m_iFireButton;		// 0 or 1
	bool	m_bCatcherOpen;
	bool	m_bCommitted;		// the ball is out: no more revoking
	bool	m_bSolved;
	bool	m_bOver;			// game over
	EHANDLE	m_hScientist;
	EHANDLE	m_hBall;
	bool	m_bBallExpected;
	float	m_flBallFired;
	Vector	m_vecLaunchDir;
	bool	m_bBounced;
	bool	m_bDoomed;			// fired with the catcher closed

	// --- rebuilt on load ---
	int		m_nWait;
	Vector	m_vecWait[LAB_MAX_CITIZENS];
	float	m_flWaitYaw[LAB_MAX_CITIZENS];
	Vector	m_vecConsole;
	float	m_flConsoleYaw;
	Vector	m_vecPress[2];
	float	m_flPressYaw[2];
	Vector	m_vecCatch;

	COutputEvent	m_OnLaunch;
	COutputEvent	m_OnCatcherOpen;
	COutputEvent	m_OnCatcherClose;
	COutputEvent	m_OnBallCaught;
	COutputEvent	m_OnScientistKilled;
	COutputEvent	m_OnCitizenKilled;
	COutputEvent	m_OnCower;
	COutputEvent	m_OnOperatorArrived;
	COutputEvent	m_OnPermitRefused;
};

LINK_ENTITY_TO_CLASS( logic_hanoch_plasmalab, CLogicHanochPlasmaLab );

BEGIN_DATADESC( CLogicHanochPlasmaLab )
	DEFINE_KEYFIELD( m_iszModels, FIELD_STRING, "models" ),
	DEFINE_KEYFIELD( m_iszWaitPrefix, FIELD_STRING, "waitprefix" ),
	DEFINE_KEYFIELD( m_iszConsoleSpot, FIELD_STRING, "consolespot" ),
	DEFINE_KEYFIELD( m_iszPressSpot1, FIELD_STRING, "pressspot1" ),
	DEFINE_KEYFIELD( m_iszPressSpot2, FIELD_STRING, "pressspot2" ),
	DEFINE_KEYFIELD( m_iszButton1, FIELD_STRING, "button1" ),
	DEFINE_KEYFIELD( m_iszButton2, FIELD_STRING, "button2" ),
	DEFINE_KEYFIELD( m_iszScientist, FIELD_STRING, "scientist" ),
	DEFINE_KEYFIELD( m_iszCatchPoint, FIELD_STRING, "catchpoint" ),
	DEFINE_KEYFIELD( m_iszLauncher, FIELD_STRING, "launcher" ),
	DEFINE_KEYFIELD( m_iszOcc1, FIELD_STRING, "occ1" ),
	DEFINE_KEYFIELD( m_iszOcc2, FIELD_STRING, "occ2" ),
	DEFINE_KEYFIELD( m_iszOcc3, FIELD_STRING, "occ3" ),
	DEFINE_KEYFIELD( m_iszOcc4, FIELD_STRING, "occ4" ),
	DEFINE_KEYFIELD( m_iszStatus1, FIELD_STRING, "status1" ),
	DEFINE_KEYFIELD( m_iszStatus2, FIELD_STRING, "status2" ),
	DEFINE_KEYFIELD( m_iszStatus3, FIELD_STRING, "status3" ),
	DEFINE_KEYFIELD( m_iszStatus4, FIELD_STRING, "status4" ),
	DEFINE_KEYFIELD( m_nCitizens, FIELD_INTEGER, "citizens" ),
	DEFINE_KEYFIELD( m_nTechnician, FIELD_INTEGER, "technician" ),
	DEFINE_KEYFIELD( m_nReckless, FIELD_INTEGER, "reckless" ),
	DEFINE_KEYFIELD( m_nNervous, FIELD_INTEGER, "nervous" ),
	DEFINE_KEYFIELD( m_flStressTime, FIELD_FLOAT, "stresstime" ),
	DEFINE_KEYFIELD( m_bRandomButtons, FIELD_BOOLEAN, "randombuttons" ),
	DEFINE_KEYFIELD( m_flBallSpeed, FIELD_FLOAT, "ballspeed" ),

	DEFINE_FIELD( m_bSpawned, FIELD_BOOLEAN ),
	DEFINE_AUTO_ARRAY( m_hNPC, FIELD_EHANDLE ),
	DEFINE_AUTO_ARRAY( m_hSS, FIELD_EHANDLE ),
	DEFINE_AUTO_ARRAY( m_iState, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_iWait, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_iStep, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_flNextStep, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_bMoving, FIELD_BOOLEAN ),
	DEFINE_AUTO_ARRAY( m_flMoveStart, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_flPendingBegin, FIELD_TIME ),
	DEFINE_AUTO_ARRAY( m_iPressOnArrive, FIELD_INTEGER ),
	DEFINE_AUTO_ARRAY( m_vecTarget, FIELD_POSITION_VECTOR ),
	DEFINE_FIELD( m_iOperator, FIELD_INTEGER ),
	DEFINE_FIELD( m_iFireButton, FIELD_INTEGER ),
	DEFINE_FIELD( m_bCatcherOpen, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bCommitted, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bSolved, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bOver, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_hScientist, FIELD_EHANDLE ),
	DEFINE_FIELD( m_hBall, FIELD_EHANDLE ),
	DEFINE_FIELD( m_bBallExpected, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_flBallFired, FIELD_TIME ),
	DEFINE_FIELD( m_vecLaunchDir, FIELD_VECTOR ),
	DEFINE_FIELD( m_bBounced, FIELD_BOOLEAN ),
	DEFINE_FIELD( m_bDoomed, FIELD_BOOLEAN ),

	DEFINE_THINKFUNC( LabThink ),

	DEFINE_INPUTFUNC( FIELD_INTEGER, "Permit", InputPermit ),
	DEFINE_INPUTFUNC( FIELD_INTEGER, "Revoke", InputRevoke ),

	DEFINE_OUTPUT( m_OnLaunch, "OnLaunch" ),
	DEFINE_OUTPUT( m_OnCatcherOpen, "OnCatcherOpen" ),
	DEFINE_OUTPUT( m_OnCatcherClose, "OnCatcherClose" ),
	DEFINE_OUTPUT( m_OnBallCaught, "OnBallCaught" ),
	DEFINE_OUTPUT( m_OnScientistKilled, "OnScientistKilled" ),
	DEFINE_OUTPUT( m_OnCitizenKilled, "OnCitizenKilled" ),
	DEFINE_OUTPUT( m_OnCower, "OnCower" ),
	DEFINE_OUTPUT( m_OnOperatorArrived, "OnOperatorArrived" ),
	DEFINE_OUTPUT( m_OnPermitRefused, "OnPermitRefused" ),
END_DATADESC()

CLogicHanochPlasmaLab::CLogicHanochPlasmaLab()
{
	m_nCitizens = 3;
	m_nTechnician = 3;
	m_nReckless = 2;
	m_nNervous = 1;
	m_flStressTime = 5.0f;
	m_bRandomButtons = true;
	m_flBallSpeed = 450.0f;

	m_bSpawned = false;
	m_iOperator = -1;
	m_iFireButton = 0;
	m_bCatcherOpen = false;
	m_bCommitted = m_bSolved = m_bOver = false;
	m_bBallExpected = m_bBounced = m_bDoomed = false;
	m_flBallFired = 0.0f;
	m_vecLaunchDir = vec3_origin;
	m_nWait = 0;
	for ( int i = 0; i < LAB_MAX_CITIZENS; i++ )
	{
		m_iState[i] = OP_WAITING;
		m_iWait[i] = i;
		m_iStep[i] = 0;
		m_flNextStep[i] = m_flMoveStart[i] = m_flPendingBegin[i] = 0.0f;
		m_bMoving[i] = false;
		m_iPressOnArrive[i] = 0;
		m_vecTarget[i] = vec3_origin;
	}
}

static void DefaultString( string_t &isz, const char *pszDefault )
{
	if ( isz == NULL_STRING )
		isz = AllocPooledString( pszDefault );
}

void CLogicHanochPlasmaLab::Spawn( void )
{
	DefaultString( m_iszWaitPrefix, "wait_" );
	DefaultString( m_iszConsoleSpot, "console_spot" );
	DefaultString( m_iszPressSpot1, "press_spot_1" );
	DefaultString( m_iszPressSpot2, "press_spot_2" );
	DefaultString( m_iszButton1, "lab_button_1" );
	DefaultString( m_iszButton2, "lab_button_2" );
	DefaultString( m_iszScientist, "scientist" );
	DefaultString( m_iszCatchPoint, "ball_catch" );
	DefaultString( m_iszLauncher, "ball_launcher" );
	DefaultString( m_iszOcc1, "Ration_clerk" );
	DefaultString( m_iszOcc2, "Plasma_line_cleaner" );
	DefaultString( m_iszOcc3, "Dark_matter_technician" );
	DefaultString( m_iszOcc4, "Unassigned" );
	DefaultString( m_iszStatus1, "Anxious" );
	DefaultString( m_iszStatus2, "Eager" );
	DefaultString( m_iszStatus3, "Calm" );
	DefaultString( m_iszStatus4, "Calm" );
	if ( GetEntityName() == NULL_STRING )
		SetName( AllocPooledString( "plasmalab" ) );

	m_nCitizens = clamp( m_nCitizens, 1, LAB_MAX_CITIZENS );
	if ( m_flBallSpeed < 100.0f )
		m_flBallSpeed = 450.0f;

	Precache();
	SetThink( &CLogicHanochPlasmaLab::LabThink );
	SetNextThink( gpGlobals->curtime + 0.2f );
}

void CLogicHanochPlasmaLab::Precache( void )
{
	BaseClass::Precache();

	const char *pszPool = STRING( m_iszModels );
	CUtlStringList models;
	V_SplitString( ( pszPool && pszPool[0] ) ? pszPool : s_LabModels, ",", models );
	for ( int i = 0; i < models.Count(); i++ )
	{
		char szModel[MAX_PATH];
		Q_snprintf( szModel, sizeof( szModel ), "models/humans/%s.mdl", models[i] );
		PrecacheModel( szModel );
	}
	UTIL_PrecacheOther( "npc_citizen" );
	PrecacheScriptSound( "NPC_CombineBall.KillImpact" );
}

void CLogicHanochPlasmaLab::Activate( void )
{
	BaseClass::Activate();
	CollectSpots();		// also after loading a save game
}

CBaseEntity *CLogicHanochPlasmaLab::FindNamed( string_t iszName )
{
	if ( iszName == NULL_STRING )
		return NULL;
	return gEntList.FindEntityByName( NULL, STRING( iszName ) );
}

void CLogicHanochPlasmaLab::CollectSpots( void )
{
	m_nWait = 0;
	for ( int i = 0; i < m_nCitizens; i++ )
	{
		char szName[128];
		Q_snprintf( szName, sizeof( szName ), "%s%d", STRING( m_iszWaitPrefix ), i + 1 );
		CBaseEntity *pSpot = gEntList.FindEntityByName( NULL, szName );
		if ( !pSpot )
		{
			Warning( "%s: no info_target named %s\n", GetDebugName(), szName );
			m_vecWait[i] = GetAbsOrigin();
			m_flWaitYaw[i] = 0.0f;
			continue;
		}
		m_vecWait[i] = pSpot->GetAbsOrigin();
		m_flWaitYaw[i] = pSpot->GetAbsAngles().y;
		m_nWait++;
	}

	CBaseEntity *pEnt = FindNamed( m_iszConsoleSpot );
	m_vecConsole = pEnt ? pEnt->GetAbsOrigin() : GetAbsOrigin();
	m_flConsoleYaw = pEnt ? pEnt->GetAbsAngles().y : 0.0f;
	if ( !pEnt )
		Warning( "%s: no console spot named %s\n", GetDebugName(), STRING( m_iszConsoleSpot ) );

	for ( int b = 0; b < 2; b++ )
	{
		pEnt = FindNamed( PressSpotName( b ) );
		m_vecPress[b] = pEnt ? pEnt->GetAbsOrigin() : m_vecConsole;
		m_flPressYaw[b] = pEnt ? pEnt->GetAbsAngles().y : m_flConsoleYaw;
		if ( !pEnt )
			Warning( "%s: no press spot named %s\n", GetDebugName(), STRING( PressSpotName( b ) ) );
	}

	pEnt = FindNamed( m_iszCatchPoint );
	m_vecCatch = pEnt ? pEnt->GetAbsOrigin() : vec3_origin;
	if ( !pEnt )
		Warning( "%s: no catch point named %s\n", GetDebugName(), STRING( m_iszCatchPoint ) );
}

void CLogicHanochPlasmaLab::SpawnCitizens( void )
{
	const char *pszPool = STRING( m_iszModels );
	CUtlStringList models;
	V_SplitString( ( pszPool && pszPool[0] ) ? pszPool : s_LabModels, ",", models );

	CUniformRandomStream rng;
	rng.SetSeed( (int)time( NULL ) ^ (int)( Plat_FloatTime() * 1000.0 ) );

	CUtlVector<int> modelOrder, waitOrder;
	for ( int i = 0; i < models.Count(); i++ ) modelOrder.AddToTail( i );
	for ( int i = 0; i < m_nCitizens; i++ ) waitOrder.AddToTail( i );
	for ( int i = modelOrder.Count() - 1; i > 0; i-- ) V_swap( modelOrder[i], modelOrder[ rng.RandomInt( 0, i ) ] );
	for ( int i = waitOrder.Count() - 1; i > 0; i-- ) V_swap( waitOrder[i], waitOrder[ rng.RandomInt( 0, i ) ] );

	m_iFireButton = m_bRandomButtons ? rng.RandomInt( 0, 1 ) : 0;
	DebugLog( "button %d fires, button %d works the catcher\n", m_iFireButton + 1, 2 - m_iFireButton );

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		int n = i + 1;
		m_iWait[i] = waitOrder[i];

		CBaseEntity *pEnt = CreateEntityByName( "npc_citizen" );
		if ( !pEnt )
			continue;

		char szBuf[512];
		Q_snprintf( szBuf, sizeof( szBuf ), "citizen_%d", n );
		pEnt->KeyValue( "targetname", szBuf );
		pEnt->KeyValue( "citizentype", "4" );		// Unique: use our model
		if ( models.Count() )
		{
			Q_snprintf( szBuf, sizeof( szBuf ), "models/humans/%s.mdl", models[ modelOrder[ i % models.Count() ] ] );
			pEnt->KeyValue( "model", szBuf );
		}
		Q_snprintf( szBuf, sizeof( szBuf ), "%s:%d,occupation:%s,status:%s",
			HANOCH_CTX_ID, n, STRING( Occ( i ) ), STRING( Status( i ) ) );
		pEnt->KeyValue( "ResponseContext", szBuf );
		pEnt->KeyValue( "spawnflags", "1048576" );	// Not commandable
		pEnt->KeyValue( "additionalequipment", "0" );
		pEnt->KeyValue( "FriendlyFireOverride", "1" );
		// The stamp fires OnUser2 (granted) / OnUser3 (revoked) on the citizen.
		Q_snprintf( szBuf, sizeof( szBuf ), "%s,Permit,%d,0,-1", STRING( GetEntityName() ), n );
		pEnt->KeyValue( "OnUser2", szBuf );
		Q_snprintf( szBuf, sizeof( szBuf ), "%s,Revoke,%d,0,-1", STRING( GetEntityName() ), n );
		pEnt->KeyValue( "OnUser3", szBuf );

		pEnt->SetAbsOrigin( m_vecWait[ m_iWait[i] ] );
		pEnt->SetAbsAngles( QAngle( 0, m_flWaitYaw[ m_iWait[i] ], 0 ) );
		DispatchSpawn( pEnt );
		pEnt->Activate();

		m_hNPC[i] = pEnt;
		m_iState[i] = OP_WAITING;
		DebugLog( "citizen_%d (%s) is %s at %s%d\n", n, STRING( Occ( i ) ),
			STRING( pEnt->GetModelName() ), STRING( m_iszWaitPrefix ), m_iWait[i] + 1 );
	}

	m_hScientist = FindNamed( m_iszScientist );
	if ( !m_hScientist.Get() )
		Warning( "%s: no scientist named %s\n", GetDebugName(), STRING( m_iszScientist ) );
}

//-----------------------------------------------------------------------------
// Helpers
//-----------------------------------------------------------------------------
void CLogicHanochPlasmaLab::DebugLog( const char *pszFmt, ... )
{
	if ( !hanoch_lab_debug.GetBool() )
		return;
	char szBuf[512];
	va_list args;
	va_start( args, pszFmt );
	Q_vsnprintf( szBuf, sizeof( szBuf ), pszFmt, args );
	va_end( args );
	Msg( "[plasmalab %.1f] %s", gpGlobals->curtime, szBuf );
}

// Show the game_text with this name, if the map has one.
void CLogicHanochPlasmaLab::Say( const char *pszFmt, ... )
{
	char szName[128];
	va_list args;
	va_start( args, pszFmt );
	Q_vsnprintf( szName, sizeof( szName ), pszFmt, args );
	va_end( args );

	DebugLog( "say %s\n", szName );
	CBaseEntity *pText = gEntList.FindEntityByName( NULL, szName );
	if ( !pText )
		return;
	variant_t emptyVariant;
	pText->AcceptInput( "Display", Player(), this, emptyVariant, 0 );
}

void CLogicHanochPlasmaLab::SetCtx( int i, const char *pszKey, const char *pszValue )
{
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC )
		return;
	char szBuf[128];
	Q_snprintf( szBuf, sizeof( szBuf ), "%s:%s", pszKey, pszValue );
	pNPC->AddContext( szBuf );
}

CAI_BaseNPC *CLogicHanochPlasmaLab::Npc( int i )
{
	CBaseEntity *pEnt = m_hNPC[i].Get();
	return pEnt ? pEnt->MyNPCPointer() : NULL;
}

int CLogicHanochPlasmaLab::Role( int i )
{
	int n = i + 1;
	if ( n == m_nTechnician ) return ROLE_TECHNICIAN;
	if ( n == m_nReckless ) return ROLE_RECKLESS;
	if ( n == m_nNervous ) return ROLE_NERVOUS;
	return ROLE_NONE;
}

static float YawBetween( const Vector &from, const Vector &to )
{
	Vector d = to - from;
	return RAD2DEG( atan2( d.y, d.x ) );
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

//-----------------------------------------------------------------------------
// Movement: a fresh scripted_sequence per move, like logic_hanoch_suspects.
//-----------------------------------------------------------------------------
void CLogicHanochPlasmaLab::GoTo( int i, const Vector &vecPos, float flYaw, bool bRun, const char *pszPlay )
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
	pSS->KeyValue( "targetname", szBuf );
	pSS->KeyValue( "m_iszEntity", STRING( pNPC->GetEntityName() ) );
	pSS->KeyValue( "m_iszPlay", pszPlay ? pszPlay : "" );
	pSS->KeyValue( "m_fMoveTo", bRun ? "2" : "1" );
	pSS->KeyValue( "m_flRadius", "0" );
	Q_snprintf( szBuf, sizeof( szBuf ), "%d", LAB_SS_MOVEFLAGS );
	pSS->KeyValue( "spawnflags", szBuf );
	pSS->SetAbsOrigin( vecPos );
	pSS->SetAbsAngles( QAngle( 0, flYaw, 0 ) );
	DispatchSpawn( pSS );
	pSS->Activate();

	m_hSS[i] = pSS;
	m_vecTarget[i] = vecPos;
	m_bMoving[i] = true;
	m_flPendingBegin[i] = gpGlobals->curtime + ( bWasScripted ? 0.25f : 0.05f );
	m_flMoveStart[i] = m_flPendingBegin[i];
}

// Walk to the press spot of a button; press it on arrival if bPress.
void CLogicHanochPlasmaLab::GoPress( int i, int iButton, bool bPress )
{
	const char *pszPlay = NULL;
	CAI_BaseNPC *pNPC = Npc( i );
	if ( bPress && pNPC )
	{
		// Not every citizen model has a button press: use the first one found, or none.
		static const char *s_Press[] = { "buttonpress", "pushbutton", "push_button", "press_button", "Heal", NULL };
		pszPlay = FirstSequence( pNPC, s_Press );
	}
	GoTo( i, m_vecPress[iButton], m_flPressYaw[iButton], false, pszPlay );
	m_iPressOnArrive[i] = bPress ? iButton + 1 : 0;
	DebugLog( "citizen_%d goes to button %d%s (anim %s)\n", i + 1, iButton + 1, bPress ? " to press it" : "", pszPlay ? pszPlay : "-" );
}

void CLogicHanochPlasmaLab::StartPendingScript( int i )
{
	m_flPendingBegin[i] = 0.0f;
	CBaseEntity *pSS = m_hSS[i].Get();
	if ( !pSS )
		return;
	variant_t emptyVariant;
	pSS->AcceptInput( "BeginSequence", this, this, emptyVariant, 0 );
}

void CLogicHanochPlasmaLab::StopScript( int i )
{
	if ( m_hSS[i].Get() )
		UTIL_Remove( m_hSS[i].Get() );
	m_hSS[i] = NULL;
	m_flPendingBegin[i] = 0.0f;
	m_bMoving[i] = false;
	m_iPressOnArrive[i] = 0;
}

void CLogicHanochPlasmaLab::UpdateMove( int i )
{
	if ( !m_bMoving[i] || m_flPendingBegin[i] != 0.0f )
		return;
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC )
		return;

	float flSince = gpGlobals->curtime - m_flMoveStart[i];
	if ( flSince < 0.5f )
		return;
	if ( pNPC->m_hCine.Get() != NULL && flSince < LAB_STUCK_TIME )
		return;		// still on the way (or still playing the press)

	if ( m_hSS[i].Get() )
		UTIL_Remove( m_hSS[i].Get() );
	m_hSS[i] = NULL;
	m_bMoving[i] = false;

	if ( m_iPressOnArrive[i] )
	{
		int b = m_iPressOnArrive[i] - 1;
		m_iPressOnArrive[i] = 0;
		PressButton( i, b );
	}

	switch ( m_iState[i] )
	{
	case OP_WALK_IN:
		m_iState[i] = OP_CONSOLE;
		m_iStep[i] = 0;
		m_flNextStep[i] = gpGlobals->curtime + 0.3f;
		m_OnOperatorArrived.FireOutput( Player(), this );
		DebugLog( "citizen_%d reached the console\n", i + 1 );
		break;
	case OP_WALK_OUT:
		m_iState[i] = OP_WAITING;
		DebugLog( "citizen_%d is back at the waiting spot\n", i + 1 );
		break;
	default:
		break;
	}
}

void CLogicHanochPlasmaLab::Cower( int i )
{
	CAI_BaseNPC *pNPC = Npc( i );
	if ( !pNPC )
		return;
	StopScript( i );
	m_iState[i] = OP_COWER;

	static const char *s_Play[] = { "cower", "Fear_Reaction", NULL };
	static const char *s_Idle[] = { "cower_Idle", "Fear_Reaction_Idle", "crouchidlehide", NULL };
	const char *pszPlay = FirstSequence( pNPC, s_Play );
	const char *pszIdle = FirstSequence( pNPC, s_Idle );

	CBaseEntity *pSS = CreateEntityByName( "scripted_sequence" );
	if ( pSS )
	{
		char szBuf[64];
		Q_snprintf( szBuf, sizeof( szBuf ), "%s_cower_%d", STRING( GetEntityName() ), i + 1 );
		pSS->KeyValue( "targetname", szBuf );
		pSS->KeyValue( "m_iszEntity", STRING( pNPC->GetEntityName() ) );
		pSS->KeyValue( "m_iszPlay", pszPlay ? pszPlay : "" );
		pSS->KeyValue( "m_iszPostIdle", pszIdle ? pszIdle : "" );
		pSS->KeyValue( "m_fMoveTo", "5" );		// don't move, turn to face
		pSS->KeyValue( "m_flRadius", "0" );
		Q_snprintf( szBuf, sizeof( szBuf ), "%d", LAB_SS_COWERFLAGS );
		pSS->KeyValue( "spawnflags", szBuf );
		pSS->SetAbsOrigin( pNPC->GetAbsOrigin() );
		pSS->SetAbsAngles( QAngle( 0, pNPC->GetAbsAngles().y, 0 ) );
		DispatchSpawn( pSS );
		pSS->Activate();
		m_hSS[i] = pSS;
		m_flPendingBegin[i] = gpGlobals->curtime + 0.25f;
	}
	DebugLog( "citizen_%d cowers (play '%s', idle '%s')\n", i + 1, pszPlay ? pszPlay : "-", pszIdle ? pszIdle : "-" );
}

//-----------------------------------------------------------------------------
// Puzzle
//-----------------------------------------------------------------------------
void CLogicHanochPlasmaLab::SetCatcher( bool bOpen )
{
	if ( m_bCatcherOpen == bOpen )
		return;
	m_bCatcherOpen = bOpen;
	if ( bOpen )
		m_OnCatcherOpen.FireOutput( Player(), this );
	else
		m_OnCatcherClose.FireOutput( Player(), this );
	DebugLog( "catcher %s\n", bOpen ? "OPEN" : "CLOSED" );
}

void CLogicHanochPlasmaLab::PressButton( int i, int iButton )
{
	// Push the real func_button so it moves and clicks. It is locked so Frank
	// can't use it: unlock, press, lock again.
	CBaseEntity *pButton = FindNamed( ButtonName( iButton ) );
	if ( pButton )
	{
		variant_t emptyVariant;
		pButton->AcceptInput( "Unlock", this, this, emptyVariant, 0 );
		pButton->AcceptInput( "Press", Npc( i ), this, emptyVariant, 0 );
		pButton->AcceptInput( "Lock", this, this, emptyVariant, 0 );
	}

	if ( iButton == FireButton() )
	{
		if ( m_hBall.Get() || m_bBallExpected || m_bSolved )
			return;		// one ball at a time
		m_bBallExpected = true;
		m_bCommitted = true;
		m_bBounced = false;
		m_bDoomed = !m_bCatcherOpen;
		m_flBallFired = gpGlobals->curtime;
		m_OnLaunch.FireOutput( Npc( i ), this );
		DebugLog( "citizen_%d FIRES (catcher %s)\n", i + 1, m_bCatcherOpen ? "open" : "CLOSED" );
	}
	else
	{
		SetCatcher( !m_bCatcherOpen );
	}
}

void CLogicHanochPlasmaLab::WalkOut( int i )
{
	StopScript( i );
	m_iState[i] = OP_WALK_OUT;
	GoTo( i, m_vecWait[ m_iWait[i] ], m_flWaitYaw[ m_iWait[i] ], false, NULL );
	if ( m_iOperator == i )
		m_iOperator = -1;

	// The scientist resets the line for the next operator.
	if ( m_bCatcherOpen )
	{
		Say( "txt_sci_reset" );
		SetCatcher( false );
	}
}

void CLogicHanochPlasmaLab::InputPermit( inputdata_t &inputdata )
{
	int i = inputdata.value.Int() - 1;
	if ( i < 0 || i >= m_nCitizens || m_iState[i] == OP_DEAD )
		return;

	if ( m_bSolved || m_bOver )
	{
		SetCtx( i, HANOCH_CTX_PERMIT, "0" );
		return;
	}

	if ( m_iOperator >= 0 && m_iOperator != i )
	{
		// One operator at a time: the stamp doesn't take.
		SetCtx( i, HANOCH_CTX_PERMIT, "0" );
		Say( "txt_one_operator" );
		m_OnPermitRefused.FireOutput( inputdata.pActivator, this );
		DebugLog( "permit for citizen_%d refused, citizen_%d is operating\n", i + 1, m_iOperator + 1 );
		return;
	}

	m_iOperator = i;
	StopScript( i );
	m_iState[i] = OP_WALK_IN;
	GoTo( i, m_vecConsole, m_flConsoleYaw, false, NULL );
	Say( "txt_permit_%d", i + 1 );
	DebugLog( "citizen_%d got the permit, walks to the console\n", i + 1 );
}

void CLogicHanochPlasmaLab::InputRevoke( inputdata_t &inputdata )
{
	int i = inputdata.value.Int() - 1;
	if ( i < 0 || i >= m_nCitizens || m_iState[i] == OP_DEAD )
		return;
	if ( i != m_iOperator )
		return;

	if ( m_bCommitted || m_bSolved || m_bOver )
	{
		Say( "txt_too_late" );
		return;
	}

	bool bWasCowering = ( m_iState[i] == OP_COWER );
	Say( bWasCowering ? "txt_revoke_cower_%d" : "txt_revoke_%d", i + 1 );
	if ( Role( i ) == ROLE_NERVOUS && bWasCowering )
		SetCtx( i, "status", "Shaken" );
	WalkOut( i );
	DebugLog( "citizen_%d lost the permit, walks back\n", i + 1 );
}

// The role script at the console. One step per call once its time has come.
void CLogicHanochPlasmaLab::RunConsole( int i )
{
	if ( m_bMoving[i] || m_flPendingBegin[i] != 0.0f || gpGlobals->curtime < m_flNextStep[i] )
		return;

	int &step = m_iStep[i];
	float now = gpGlobals->curtime;

	switch ( Role( i ) )
	{
	case ROLE_TECHNICIAN:
		switch ( step )
		{
		case 0: Say( "txt_arrive_%d", i + 1 ); m_flNextStep[i] = now + 2.5f; step++; break;
		case 1: GoPress( i, CatchButton(), true ); step++; break;
		case 2: m_flNextStep[i] = now + 1.5f; step++; break;
		case 3: GoPress( i, FireButton(), true ); step++; break;
		default: break;		// the ball does the rest
		}
		break;

	case ROLE_RECKLESS:
		switch ( step )
		{
		case 0: Say( "txt_arrive_%d", i + 1 ); m_flNextStep[i] = now + 1.5f; step++; break;
		case 1: GoPress( i, FireButton(), true ); step++; break;
		case 2: m_flNextStep[i] = now + 0.8f; step++; break;
		case 3: GoPress( i, CatchButton(), true ); step++; break;
		default: break;
		}
		break;

	case ROLE_NERVOUS:
		switch ( step )
		{
		case 0: Say( "txt_arrive_%d", i + 1 ); m_flNextStep[i] = now + 2.0f; step++; break;
		case 1: GoPress( i, 0, false ); step++; break;
		case 2: Say( "txt_stress_%d_a", i + 1 ); m_flNextStep[i] = now + 0.5f * m_flStressTime; step++; break;
		case 3: GoPress( i, 1, false ); step++; break;
		case 4: m_flNextStep[i] = now + 0.5f * m_flStressTime; step++; break;
		case 5: GoTo( i, m_vecConsole, m_flConsoleYaw, false, NULL ); step++; break;
		case 6:
			Say( "txt_stress_%d_b", i + 1 );
			SetCtx( i, "status", "Panicking" );
			m_flNextStep[i] = now + 3.0f;
			step++;
			break;
		case 7:
			Say( "txt_cower_%d", i + 1 );
			Cower( i );
			m_OnCower.FireOutput( Player(), this );
			step++;
			break;
		default: break;
		}
		break;

	default:
		// Anyone without a role just stands there until the permit is revoked.
		if ( step == 0 ) { Say( "txt_arrive_%d", i + 1 ); m_flNextStep[i] = now + 4.0f; step++; }
		break;
	}
}

void CLogicHanochPlasmaLab::KillScientist( CBaseEntity *pBall )
{
	CBaseEntity *pSci = m_hScientist.Get();
	if ( !pSci || !pSci->IsAlive() )
		return;
	DebugLog( "the ball hits the scientist\n" );
	pSci->EmitSound( "NPC_CombineBall.KillImpact" );
	CBaseEntity *pAttacker = pBall ? pBall : this;
	CTakeDamageInfo info( pAttacker, pAttacker, pSci->GetHealth() * 10.0f + 1000.0f, DMG_DISSOLVE );
	info.SetDamagePosition( pSci->WorldSpaceCenter() );
	pSci->TakeDamage( info );
}

// Track the ball: caught, or (fired with the catcher shut) back into the scientist.
void CLogicHanochPlasmaLab::UpdateBall( void )
{
	if ( m_bBallExpected && !m_hBall.Get() )
	{
		CBaseEntity *pLauncher = FindNamed( m_iszLauncher );
		Vector vecFrom = pLauncher ? pLauncher->GetAbsOrigin() : GetAbsOrigin();
		CBaseEntity *pBest = NULL;
		float flBest = 256.0f;
		CBaseEntity *pEnt = NULL;
		while ( ( pEnt = gEntList.FindEntityByClassname( pEnt, "prop_combine_ball" ) ) != NULL )
		{
			float fl = ( pEnt->GetAbsOrigin() - vecFrom ).Length();
			if ( fl < flBest ) { flBest = fl; pBest = pEnt; }
		}
		if ( pBest )
		{
			m_hBall = pBest;
			m_bBallExpected = false;
			Vector vel;
			pBest->GetVelocity( &vel, NULL );
			m_vecLaunchDir = vel;
			if ( VectorNormalize( m_vecLaunchDir ) < 1.0f && pLauncher )
				AngleVectors( pLauncher->GetAbsAngles(), &m_vecLaunchDir );
			DebugLog( "tracking the ball\n" );
		}
		else if ( gpGlobals->curtime - m_flBallFired > LAB_BALL_TIMEOUT )
		{
			Warning( "%s: OnLaunch fired but no prop_combine_ball showed up near %s\n", GetDebugName(), STRING( m_iszLauncher ) );
			m_bBallExpected = false;
			if ( m_bDoomed )
				KillScientist( NULL );	// keep the rules even if the launcher is broken
		}
		return;
	}

	CBaseEntity *pBall = m_hBall.Get();
	if ( !pBall )
	{
		if ( m_bDoomed && !m_bOver )
		{
			// The ball died without reaching him (odd physics): the rule still stands.
			DebugLog( "ball gone before it reached the scientist\n" );
			KillScientist( NULL );
		}
		m_bDoomed = false;
		return;
	}

	Vector vecBall = pBall->GetAbsOrigin();
	IPhysicsObject *pPhys = pBall->VPhysicsGetObject();
	Vector vel;
	pBall->GetVelocity( &vel, NULL );
	float flSpeed = MAX( vel.Length(), m_flBallSpeed );

	if ( m_bCatcherOpen && !m_bDoomed )
	{
		if ( ( vecBall - m_vecCatch ).Length() < LAB_CATCH_RADIUS )
		{
			variant_t emptyVariant;
			pBall->AcceptInput( "Socketed", this, this, emptyVariant, 0 );
			m_hBall = NULL;
			m_bSolved = true;
			if ( m_iOperator >= 0 )
				m_iState[m_iOperator] = OP_DONE;
			m_OnBallCaught.FireOutput( Player(), this );
			DebugLog( "ball CAUGHT: solved\n" );
			return;
		}
		// Gentle homing so a slightly-off launch still lands in the catcher.
		if ( pPhys )
		{
			Vector vecDir = m_vecCatch - vecBall;
			VectorNormalize( vecDir );
			Vector vecNew = vecDir * flSpeed;
			pPhys->SetVelocity( &vecNew, NULL );
		}
		return;
	}

	if ( !m_bDoomed )
		return;

	if ( !m_bBounced )
	{
		// Wait for it to come back off the closed shutter.
		if ( DotProduct( vel, m_vecLaunchDir ) < 0.0f )
		{
			m_bBounced = true;
			DebugLog( "ball rebounded off the closed catcher\n" );
		}
		return;
	}

	CBaseEntity *pSci = m_hScientist.Get();
	if ( !pSci || !pSci->IsAlive() )
		return;

	Vector vecTarget = pSci->WorldSpaceCenter();
	if ( ( vecTarget - vecBall ).Length() < LAB_HIT_RADIUS )
	{
		KillScientist( pBall );
		m_bDoomed = false;
		return;
	}
	if ( pPhys )
	{
		Vector vecDir = vecTarget - vecBall;
		VectorNormalize( vecDir );
		Vector vecNew = vecDir * flSpeed;
		pPhys->SetVelocity( &vecNew, NULL );
	}
}

void CLogicHanochPlasmaLab::CheckDeaths( void )
{
	if ( !m_bOver )
	{
		CBaseEntity *pSci = m_hScientist.Get();
		if ( !pSci || !pSci->IsAlive() )
		{
			m_bOver = true;
			DebugLog( "scientist dead: game over\n" );
			m_OnScientistKilled.FireOutput( Player(), this );
		}
	}

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		if ( m_iState[i] == OP_DEAD )
			continue;
		CAI_BaseNPC *pNPC = Npc( i );
		if ( pNPC && pNPC->IsAlive() )
			continue;
		m_iState[i] = OP_DEAD;
		StopScript( i );
		if ( m_iOperator == i )
			m_iOperator = -1;
		if ( !m_bOver )
		{
			m_bOver = true;
			DebugLog( "citizen_%d dead: game over\n", i + 1 );
			m_OnCitizenKilled.FireOutput( Player(), this );
		}
	}
}

void CLogicHanochPlasmaLab::LabThink( void )
{
	SetNextThink( gpGlobals->curtime + LAB_THINK );

	if ( !m_bSpawned )
	{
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
	if ( m_bOver )
		return;

	UpdateBall();

	for ( int i = 0; i < m_nCitizens; i++ )
	{
		UpdateMove( i );
		if ( m_iState[i] == OP_CONSOLE && !m_bSolved )
			RunConsole( i );
	}
}
