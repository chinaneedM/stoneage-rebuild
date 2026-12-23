"""Source-scoped floor117 wallet reference transaction, not yet live-bound.

The source branch evidence covers fee calculation and pre-effect boundaries.
This local reference deliberately requires explicit confirmation even for the
zero-balance target, and a valid local wallet cap; it is not a native callback.
"""
from dataclasses import replace
from types import MappingProxyType
from tools.stoneage_singleplayer_domain import MapPosition

SITE=(117,6,5)
PAID_TARGET=(110,23,27)
ZERO_TARGET=(117,225,13)
CAPS=tuple(1_000_000+1_800_000*n for n in range(6))

def wallet_terms(balance,cap):
    if type(cap) is not int or cap not in CAPS or type(balance) is not int or not 0<=balance<=cap:
        return None
    if balance==0:return (0,ZERO_TARGET)
    return (balance if balance<10 else balance*9//10,PAID_TARGET)

def wallet117_quote(session,row):
    if row.get("wallet117_reference") is not True or session.world_profile!="recovered25":
        return "UNQUALIFIED",None
    if (row.get("floor"),row.get("x"),row.get("y"))!=SITE:
        return "UNQUALIFIED",None
    p=session.player_position
    if p.floor_id!=SITE[0] or abs(p.x-SITE[1])+abs(p.y-SITE[2])!=1:
        return "NOT_ADJACENT",None
    character=session.player_state.character
    if character is None:return "UNKNOWN_WALLET",None
    from tools.stoneage_map_world_shop import wallet_cap
    terms=wallet_terms(character.fields.get("gold"),wallet_cap(session))
    return ("AVAILABLE",terms) if terms is not None else ("UNKNOWN_WALLET",None)

def dispatch_wallet117(facade,session,row,*,confirmed,expected_terms):
    status,terms=wallet117_quote(session,row)
    if status!="AVAILABLE":return session,status,0
    if confirmed is not True:return session,"CANCELLED",0
    if terms!=expected_terms:return session,"QUOTE_CHANGED",0
    fee,target=terms
    facade.read_viewport(session,radius=1)
    landed=replace(session,player_position=MapPosition(*target))
    facade.read_viewport(landed,radius=1)
    if not fee:return landed,"REFERENCE_COMPLETE",0
    state=session.player_state
    fields=dict(state.character.fields);fields["gold"]-=fee
    return replace(landed,player_state=replace(state,character=replace(
        state.character,fields=MappingProxyType(fields)))),"REFERENCE_COMPLETE",fee
