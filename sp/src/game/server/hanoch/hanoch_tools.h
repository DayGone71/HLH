//=============================================================================
//
// Hanoch - shared helpers for Frank's non-lethal tools (scanner, stamp, ...)
//
// How the tools talk to a map (all set up in Hammer, no code per map):
//
//   Citizen ID   NPC keyvalue  ResponseContext  "citizenid:7"
//   Permit       NPC context   "permit:1" (has permit) or "permit:0" / missing (no permit).
//                Give a citizen a permit from the start with
//                ResponseContext  "citizenid:7,permit:1"
//
//   Outputs the tools fire ON THE NPC, so you hook them up on the NPC itself:
//     OnUser1   the NPC was scanned
//     OnUser2   the NPC was stamped and now HAS a permit
//     OnUser3   the NPC was stamped and LOST its permit
//   The player is the !activator for all three.
//
//=============================================================================
#ifndef HANOCH_TOOLS_H
#define HANOCH_TOOLS_H
#pragma once

#include "player.h"

#define HANOCH_CTX_ID		"citizenid"
#define HANOCH_CTX_PERMIT	"permit"

// The NPC the player is looking at within flRange units, or NULL.
inline CBaseEntity *Hanoch_ToolTarget( CBasePlayer *pPlayer, float flRange )
{
	Vector vecStart = pPlayer->Weapon_ShootPosition();
	Vector vecForward;
	pPlayer->EyeVectors( &vecForward );

	trace_t tr;
	UTIL_TraceLine( vecStart, vecStart + vecForward * flRange, MASK_SHOT, pPlayer, COLLISION_GROUP_NONE, &tr );

	if ( tr.m_pEnt && tr.m_pEnt->IsNPC() )
		return tr.m_pEnt;
	return NULL;
}

inline const char *Hanoch_CitizenID( CBaseEntity *pNPC )
{
	const char *psz = pNPC->GetContextValue( HANOCH_CTX_ID );
	return ( psz && psz[0] ) ? psz : NULL;
}

inline bool Hanoch_HasPermit( CBaseEntity *pNPC )
{
	const char *psz = pNPC->GetContextValue( HANOCH_CTX_PERMIT );
	return psz && psz[0] == '1';
}

// Fire one of the NPC's own OnUser1..4 outputs (nUser 1-4), with the player as !activator.
inline void Hanoch_FireUser( CBaseEntity *pNPC, int nUser, CBasePlayer *pPlayer, CBaseEntity *pCaller )
{
	char szInput[16];
	Q_snprintf( szInput, sizeof( szInput ), "FireUser%d", nUser );
	variant_t emptyVariant;
	pNPC->AcceptInput( szInput, pPlayer, pCaller, emptyVariant, 0 );
}

// Centred text a little below the crosshair. Colour is r,g,b.
inline void Hanoch_Readout( CBasePlayer *pPlayer, const char *pszText, int r, int g, int b, int nChannel )
{
	hudtextparms_t params;
	Q_memset( &params, 0, sizeof( params ) );
	params.x = -1.0f;	// centred
	params.y = 0.6f;
	params.effect = 0;
	params.r1 = r;
	params.g1 = g;
	params.b1 = b;
	params.a1 = 255;
	params.fadeinTime = 0.05f;
	params.fadeoutTime = 0.5f;
	params.holdTime = 2.0f;
	params.channel = nChannel;

	UTIL_HudMessage( pPlayer, params, pszText );
}

#endif // HANOCH_TOOLS_H
