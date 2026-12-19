"""Isolated passenger transit reference from actual airport approach saves.

Intermediate positions are vehicle-associated view snapshots, not walking
sessions or savable locations. Commit only the completed endpoint.
"""
from dataclasses import replace
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_airplane_reference import AirplaneEndpointReference,SOURCES,FEE,WAIT
from tools.stoneage_map_world_999_air_route import inspect as route_inspect
from tools.stoneage_map_world_947_stack_candidate import run
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state


def passenger_reference(facade,session,reference,source,route,*,confirmed,elapsed_fixture):
    final,status,fee=reference.dispatch(facade,session,source,confirmed=confirmed,
                                      elapsed_fixture=elapsed_fixture)
    if status!="REFERENCE_ENDPOINT":
        require(final==session and fee==0,"rejected boarding changed state")
        return session,status,0,[]
    points=route["points"]
    require(points[0]["point"][0]==source and points[-1]["point"]==[
        final.player_position.floor_id,final.player_position.x,final.player_position.y],
        "route endpoints")
    visits=[]
    for i,row in enumerate(points):
        p=MapPosition(*row["point"])
        region=facade.read_viewport(replace(final,player_position=p),radius=1).payload
        require(region.payload_sha256==row["original_payload_sha256"],"passenger view identity")
        terminal=i==len(points)-1
        require(not (p.floor_id==999 and terminal),"999 terminal forbidden")
        visits.append(dict(index=i+1,position=row["point"],original_payload_verified=True,
                           transit=p.floor_id==999,terminal=terminal,save_permitted=terminal))
    require(any(v["transit"] for v in visits),"999 transit missing")
    return final,"REFERENCE_ENDPOINT",fee,visits


def verify(a,base,carrier,approaches):
    reference=AirplaneEndpointReference.from_original(a.npc_dir)
    def inspect(stack):
        facade=facade_from_stack(stack,a)
        independent=facade_from_stack(stack,a)
        routes=route_inspect(stack,a.npc_dir)["rows"]
        out=[]
        for row in approaches["rows"]:
            source=row["source_floor"]
            if source not in SOURCES:continue
            report=dict(source=source,status=row["status"])
            out.append(report)
            if row["status"]!="ADJACENT_REACHED":continue
            require(row["independent_replay_verified"] and row["independent_disk_reopen_verified"],
                    "actual approach receipt")
            key=row["approach_save"]
            session=base.continue_game(key)
            require(facade.continue_game(key)==session==independent.continue_game(key),"origin disk identity")
            route,=(r for r in routes if r["script"]==row["argument_path"])
            before=encode_persistent_state(session.player_state)
            for confirm,wait,reason in ((False,WAIT,"CONFIRMATION_REQUIRED"),
                                        (True,WAIT-1,"WAIT_FIXTURE_REQUIRED")):
                require(passenger_reference(facade,session,reference,source,route,
                    confirmed=confirm,elapsed_fixture=wait)==(session,reason,0,[]),"negative boarding gate")
            result=passenger_reference(facade,session,reference,source,route,confirmed=True,elapsed_fixture=WAIT)
            other=passenger_reference(independent,independent.continue_game(key),reference,source,route,
                                      confirmed=True,elapsed_fixture=WAIT)
            require(result==other and encode_persistent_state(session.player_state)==before,"independent reference")
            final,status,fee,visits=result
            report.update(status=status,fee=fee,route_points=visits)
            if status!="REFERENCE_ENDPOINT":continue
            require(fee==FEE and final.player_state.character.fields["gold"]==
                    session.player_state.character.fields["gold"]-FEE and final.world_flags==session.world_flags,
                    "single debit and flags")
            require(all(not v["save_permitted"] for v in visits[:-1]),"intermediate save allowed")
            slot=f"airplane-999-passenger-reference-{source}"
            facade.save_game(slot,final)
            require(independent.continue_game(slot)==final,"terminal disk reopen")
            report.update(independent_replay_verified=True,terminal_disk_reopen_verified=True,
                          actual_approach_save=key,intermediate_saves_written=0)
        require(len(out)==2,"two source scope")
        return dict(schema="stoneage.map-world.air-passenger-transit-reference.r1",rows=out,
                    completed_references=sum(r["status"]=="REFERENCE_ENDPOINT" for r in out),
                    actual_boarding_approaches=True,native_vehicle_movement_verified=False,
                    desktop_transport_activated=False,ordinary_999_arrival=False,
                    new_active_edges=0,production_topology_changed=False)
    return run(carrier,a.client_dat_dir,a.npc_dir,a.server_map_root,a.setup,a.mapset,a.client_adrn,
        include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=inspect)["runtime_viewport"]
