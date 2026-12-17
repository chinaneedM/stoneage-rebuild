import unittest
from dataclasses import replace
from types import MappingProxyType

from tools.stoneage_singleplayer_domain import (
    EnemyVariantId,
    EquipmentSlot,
    EquippedItem,
    InventoryItem,
    InventorySlot,
    ItemTemplateId,
    NpcSession,
    PetActor,
    PetGrowthState,
    PetSkill,
    PetSlot,
    PetTemplateId,
    PersistentPlayerState,
    PlayerState,
    RuntimeObjectId,
    SinglePlayerHistoricalDomain,
)
from tools.stoneage_singleplayer_persistence import (
    PERSISTENCE_SCHEMA,
    EQUIPMENT_PERSISTENCE_SCHEMA,
    decode_persistent_state,
    dump_persistent_state,
    encode_persistent_state,
    load_persistent_state,
    restore_domain_persistent_state,
)


def make_state():
    state = PersistentPlayerState(
        character=PlayerState(
            MappingProxyType(
                {
                    "hp": 100,
                    "max_hp": 100,
                    "exp": 50,
                    "level": 5,
                    "name": "Hero",
                }
            )
        )
    )
    item = InventoryItem(
        slot=InventorySlot(3),
        template_id=ItemTemplateId(500),
        view=MappingProxyType(
            {
                "name": "visible",
                "secondary_display_text": "runtime",
                "color": 5,
            }
        ),
    )
    state.inventory[item.slot] = item

    pet = PetActor(
        slot=PetSlot(2),
        variant_id=EnemyVariantId(700),
        template_id=PetTemplateId(88),
        runtime_object_id=RuntimeObjectId(9001),
        state=MappingProxyType(
            {
                "hp": 60,
                "max_hp": 60,
                "exp": 10,
                "level": 4,
                "name": "Stone Wolf",
            }
        ),
        skills=(
            PetSkill(
                template_id=41,
                view=MappingProxyType({"skill_id": 41, "name": "Skill"}),
            ),
        ),
        growth=PetGrowthState(
            pet_rank=4,
            alloc_point=0x12131516,
            internal_vital=1800,
            internal_strength=1900,
            internal_toughness=2100,
            internal_dexterity=2200,
            variable_ai=500,
        ),
    )
    state.pets[pet.slot] = pet
    state.default_pet_slot = PetSlot(2)
    return state


class SinglePlayerPersistenceTests(unittest.TestCase):
    def test_roundtrip_persists_only_player_owned_state(self):
        state = make_state()
        payload = dump_persistent_state(state)
        self.assertEqual(
            set(payload),
            {"schema", "character", "inventory", "pets", "default_pet_slot"},
        )
        self.assertEqual(payload["schema"], PERSISTENCE_SCHEMA)
        self.assertNotIn("runtime_object_id", payload["pets"][0])

        restored = load_persistent_state(payload)
        self.assertEqual(restored.character.fields["name"], "Hero")
        self.assertEqual(
            restored.inventory[InventorySlot(3)].template_id,
            ItemTemplateId(500),
        )
        restored_pet = restored.pets[PetSlot(2)]
        self.assertEqual(restored_pet.variant_id, EnemyVariantId(700))
        self.assertEqual(restored_pet.template_id, PetTemplateId(88))
        self.assertIsNone(restored_pet.runtime_object_id)
        self.assertEqual(restored_pet.skills[0].template_id, 41)
        self.assertIsNotNone(restored_pet.growth)
        self.assertEqual(restored_pet.growth.pet_rank, 4)
        self.assertEqual(restored_pet.growth.alloc_point, 0x12131516)
        self.assertEqual(restored_pet.growth.internal_dexterity, 2200)
        self.assertEqual(restored_pet.growth.variable_ai, 500)
        self.assertEqual(restored.default_pet_slot, PetSlot(2))

    def test_independent_equipment_roundtrip_and_empty_baseline(self):
        state=make_state()
        baseline=encode_persistent_state(state)
        self.assertEqual(decode_persistent_state(baseline).equipment,{})
        for i in range(5):
            slot=EquipmentSlot(i)
            state.equipment[slot]=EquippedItem(slot,ItemTemplateId(i),{"raw":[i,0]})
        state.dead_pet_count=3
        encoded=encode_persistent_state(state)
        payload=dump_persistent_state(state)
        self.assertEqual(payload["schema"],EQUIPMENT_PERSISTENCE_SCHEMA)
        self.assertEqual(len(payload["equipment"]),5)
        restored=decode_persistent_state(encoded)
        self.assertEqual(restored.equipment,state.equipment)
        self.assertEqual(restored.inventory,state.inventory)
        self.assertEqual(restored.dead_pet_count,3)
        self.assertEqual(encode_persistent_state(restored),encoded)
        restored.equipment[EquipmentSlot(0)].view["raw"][0]=99
        self.assertEqual(state.equipment[EquipmentSlot(0)].view["raw"][0],0)
        state.equipment.clear()
        state.dead_pet_count=0
        self.assertEqual(encode_persistent_state(state),baseline)

    def test_equipment_schema_rejects_malformed_rows_and_old_schema_injection(self):
        import copy
        state=make_state()
        slot=EquipmentSlot(0)
        state.equipment[slot]=EquippedItem(slot,ItemTemplateId(0),{"x":1})
        original=dump_persistent_state(state)
        for value in (-1,5,True,1.0,"0"):
            payload=copy.deepcopy(original)
            payload["equipment"][0]["slot"]=value
            with self.assertRaises(ValueError):
                load_persistent_state(payload)
        for patch in ({"equipment":[]},{"equipment":original["equipment"]*2},
                      {"schema":PERSISTENCE_SCHEMA}):
            with self.assertRaises(ValueError):
                load_persistent_state({**original,**patch})
        state.equipment={EquipmentSlot(1):state.equipment[slot]}
        with self.assertRaises(ValueError):
            dump_persistent_state(state)

    def test_json_encoding_is_deterministic_and_roundtrips(self):
        state = make_state()
        encoded_a = encode_persistent_state(state)
        encoded_b = encode_persistent_state(state)
        self.assertEqual(encoded_a, encoded_b)

        restored = decode_persistent_state(encoded_a)
        self.assertEqual(restored.character.fields["hp"], 100)
        self.assertEqual(restored.pets[PetSlot(2)].state["name"], "Stone Wolf")

    def test_valid_r4_r5_roster_inventory_and_selection_bytes_stay_compatible(self):
        # Digest generated with the accepted pre-review encoder at 6ba50b7.
        import hashlib
        digest = hashlib.sha256()
        count = 0
        for num_pets in range(6):
            for items in (0, 1, 5, 19, 20):
                for deaths in (0, 1, 3, 2**40):
                    for default in [None, *range(num_pets)]:
                        player = make_state()
                        player.dead_pet_count = deaths
                        pet = player.pets[PetSlot(2)]
                        item = player.inventory[InventorySlot(3)]
                        player.pets = {
                            PetSlot(k): replace(
                                pet, slot=PetSlot(k), skills=pet.skills * (k + 1),
                                state={**pet.state, "name": "普通宠🐾" + str(k),
                                       "debug": {"a": [0.125, 4, None, True, "石器"]}},
                            ) for k in range(num_pets)
                        }
                        player.inventory = {
                            InventorySlot(k): replace(item, slot=InventorySlot(k))
                            for k in range(items)
                        }
                        player.default_pet_slot = None if default is None else PetSlot(default)
                        data = encode_persistent_state(player)
                        self.assertEqual(encode_persistent_state(decode_persistent_state(data)), data)
                        digest.update(data.encode("utf-8"))
                        count += 1
        self.assertEqual(count, 420)
        self.assertEqual(digest.hexdigest(),
                         "89001e81d66ceb8fb011eb01e7ed974113066e345f2175985c5a817bf4000ae9")

    def test_text_rejects_duplicate_names_and_nonfinite_tokens_at_any_depth(self):
        state = make_state()
        state.dead_pet_count = 3
        data = encode_persistent_state(state)
        self.assertIn('"dead_pet_count":3', data)
        self.assertIn('"hp":60', data)
        for corrupt in (
            data.replace('"dead_pet_count":3', '"dead_pet_count":3,"dead_pet_count":0'),
            data.replace('"hp":60', r'"hp":60,"h\u0070":0'),
            data.replace('"hp":60', '"hp":NaN'),
            data.replace('"hp":60', '"hp":Infinity'),
            data.replace('"hp":60', '"hp":-Infinity'),
            data.replace('"hp":60', '"hp":1e9999'),
        ):
            with self.subTest(corrupt=corrupt[-100:]), self.assertRaises(ValueError):
                decode_persistent_state(corrupt)
        # Names in separate records may repeat, and finite decimal metadata is valid.
        finite = data.replace('"hp":60', '"hp":60,"ratio":1.25e-1')
        self.assertEqual(decode_persistent_state(finite).pets[PetSlot(2)].state["ratio"], 0.125)

    def test_direct_import_checks_nested_numbers_before_replacing_player(self):
        domain = SinglePlayerHistoricalDomain(persistent=make_state())
        initial = domain.persistent
        before = encode_persistent_state(initial)
        for field in ("character", "inventory", "pet", "skill"):
            payload = dump_persistent_state(initial)
            record = {
                "character": payload["character"],
                "inventory": payload["inventory"][0]["view"],
                "pet": payload["pets"][0]["state"],
                "skill": payload["pets"][0]["skills"][0]["view"],
            }[field]
            record["metadata"] = [{"score": float("inf")}]
            with self.subTest(field=field), self.assertRaises(ValueError):
                restore_domain_persistent_state(domain, payload)
            self.assertIs(domain.persistent, initial)
            self.assertEqual(encode_persistent_state(domain.persistent), before)

    def test_import_export_and_live_records_own_separate_nested_values(self):
        def fields(payload):
            return (
                payload["character"],
                payload["inventory"][0]["view"],
                payload["pets"][0]["state"],
                payload["pets"][0]["skills"][0]["view"],
            )

        source = dump_persistent_state(make_state())
        for record in fields(source):
            record["metadata"] = [{"selection": 0, "history": [None, -1]}]
        player = load_persistent_state(source)
        clean = encode_persistent_state(player)
        snapshot = dump_persistent_state(player)
        for record in fields(source):
            record["metadata"][0]["selection"] = 4
        self.assertEqual(encode_persistent_state(player), clean)
        for record in fields(snapshot):
            record["metadata"][0]["history"].append(3)
        self.assertEqual(encode_persistent_state(player), clean)
        other = dump_persistent_state(player)
        player.character.fields["metadata"][0]["history"].append(2)
        self.assertEqual(other["character"]["metadata"][0]["history"], [None, -1])
        self.assertEqual(encode_persistent_state(load_persistent_state(other)), clean)

    def test_non_string_keys_cannot_change_identity_during_save_or_restore(self):
        domain = SinglePlayerHistoricalDomain(persistent=make_state())
        initial = domain.persistent
        before = encode_persistent_state(initial)
        for wrong in ({87: 0}, {True: 0}, {None: 1}, {0.5: 0}, {87: -1, "87": 4}):
            with self.subTest(keys=list(wrong)):
                payload = dump_persistent_state(initial)
                payload["character"]["nested"] = [wrong]
                with self.assertRaises(ValueError):
                    restore_domain_persistent_state(domain, payload)
                self.assertIs(domain.persistent, initial)
                self.assertEqual(encode_persistent_state(initial), before)
                raw = make_state()
                raw.character = PlayerState({"nested": (wrong,)})
                with self.assertRaises(ValueError):
                    encode_persistent_state(raw)
        payload = dump_persistent_state(initial)
        payload.update({1: 0, "unknown": 0})
        with self.assertRaises(ValueError):
            restore_domain_persistent_state(domain, payload)
        self.assertIs(domain.persistent, initial)
        cycle = []
        cycle.append(cycle)
        with self.assertRaises(ValueError):
            encode_persistent_state(PersistentPlayerState(character=PlayerState({"cycle": cycle})))

    def test_optional_metadata_is_independent_of_default_pet_on_disk(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore

        # A synthetic extension key has no assigned meaning in any historic build.
        cases = [{}] + [{"opaque": value} for value in (None, -1, 0, 1, 2, 3, 4)]
        with TemporaryDirectory() as root:
            store = LocalFilesystemPersistenceStore(Path(root))
            for deaths in (0, 1):
                for selected in (None, 0, 1, 2, 3, 4):
                    for extension in cases:
                        with self.subTest(deaths=deaths, selected=selected, fields=extension):
                            state = make_state()
                            pet = state.pets.pop(PetSlot(2))
                            state.default_pet_slot = None
                            if selected is not None:
                                slot = PetSlot(selected)
                                state.pets[slot] = replace(pet, slot=slot)
                                state.default_pet_slot = slot
                            state.character = PlayerState(extension)
                            state.dead_pet_count = deaths
                            encoded = encode_persistent_state(state)
                            store.save("one-slot", encoded)
                            stored = LocalFilesystemPersistenceStore(Path(root)).load("one-slot")
                            restored = decode_persistent_state(stored)
                            self.assertEqual(dict(restored.character.fields), extension)
                            self.assertEqual(restored.default_pet_slot, state.default_pet_slot)
                            self.assertEqual(restored.dead_pet_count, deaths)
                            self.assertEqual(encode_persistent_state(restored), encoded)

    def test_restore_replaces_only_persistent_partition(self):
        domain = SinglePlayerHistoricalDomain()
        domain.world.player_position = None
        domain.interactions.npc_sessions[7] = NpcSession(
            sequence_number=7,
            source_runtime_object_id=RuntimeObjectId(123),
            window_type=1,
            button_mask_or_type=1,
            data="session",
        )

        payload = dump_persistent_state(make_state())
        restore_domain_persistent_state(domain, payload)

        self.assertEqual(domain.persistent.character.fields["name"], "Hero")
        self.assertIsNone(domain.world.player_position)
        self.assertIn(7, domain.interactions.npc_sessions)

    def test_schema_and_shape_are_strict(self):
        payload = dump_persistent_state(make_state())

        wrong_schema = dict(payload)
        wrong_schema["schema"] = "stoneage.singleplayer.persistence.r999"
        with self.assertRaises(ValueError):
            load_persistent_state(wrong_schema)

        extra = dict(payload)
        extra["world"] = {}
        with self.assertRaises(ValueError):
            load_persistent_state(extra)

        missing = dict(payload)
        del missing["pets"]
        with self.assertRaises(ValueError):
            load_persistent_state(missing)

    def test_r1_payload_migrates_without_inventing_hidden_pet_growth(self):
        payload = dump_persistent_state(make_state())
        payload["schema"] = "stoneage.singleplayer.persistence.r1"
        del payload["default_pet_slot"]
        for pet in payload["pets"]:
            del pet["growth"]

        restored = load_persistent_state(payload)
        self.assertIsNone(restored.pets[PetSlot(2)].growth)
        self.assertIsNone(restored.default_pet_slot)
    def test_r2_payload_migrates_variable_ai_to_zero(self):
        payload = dump_persistent_state(make_state())
        payload["schema"] = "stoneage.singleplayer.persistence.r2"
        del payload["default_pet_slot"]
        for pet in payload["pets"]:
            if pet["growth"] is not None:
                del pet["growth"]["variable_ai"]

        restored = load_persistent_state(payload)
        self.assertIsNotNone(restored.pets[PetSlot(2)].growth)
        self.assertEqual(restored.pets[PetSlot(2)].growth.variable_ai, 0)
        self.assertIsNone(restored.default_pet_slot)

    def test_r3_payload_migrates_without_default_pet_selection(self):
        payload = dump_persistent_state(make_state())
        payload["schema"] = "stoneage.singleplayer.persistence.r3"
        del payload["default_pet_slot"]

        restored = load_persistent_state(payload)
        self.assertEqual(
            restored.pets[PetSlot(2)].growth.variable_ai,
            500,
        )
        self.assertIsNone(restored.default_pet_slot)

    def test_r4_selection_and_growth_survive_upgrade_without_a_death_counter(self):
        payload = dump_persistent_state(make_state())
        self.assertEqual(payload["schema"], "stoneage.singleplayer.persistence.r4")
        state = load_persistent_state(payload)
        self.assertEqual(state.dead_pet_count, 0)
        self.assertEqual(state.default_pet_slot, PetSlot(2))
        self.assertEqual(state.pets[PetSlot(2)].growth.variable_ai, 500)
        state.dead_pet_count = 3
        upgraded = dump_persistent_state(state)
        self.assertEqual(upgraded["schema"], "stoneage.singleplayer.persistence.r5")
        self.assertEqual(load_persistent_state(upgraded).dead_pet_count, 3)
        with self.assertRaisesRegex(ValueError, "unknown keys"):
            load_persistent_state({**payload, "dead_pet_count": 3})
        del upgraded["dead_pet_count"]
        with self.assertRaisesRegex(ValueError, "missing keys"):
            load_persistent_state(upgraded)

    def test_death_counter_rejects_negative_and_noninteger_values_on_both_paths(self):
        for bad in (True, 1.1, "2", -1, None):
            with self.subTest(value=bad):
                state = make_state()
                payload = dump_persistent_state(state)
                payload["schema"] = "stoneage.singleplayer.persistence.r5"
                state.dead_pet_count = payload["dead_pet_count"] = bad
                for fn, value in ((load_persistent_state, payload), (encode_persistent_state, state)):
                    with self.assertRaisesRegex(ValueError, "dead_pet_count"):
                        fn(value)

    def test_invalid_owned_values_cannot_be_silently_normalized_before_saving(self):
        for bad in (True, "2", 2.75):
            for key in ("inventory", "variant", "template", "skill", "pet_rank",
                        "alloc_point", "internal_vital", "internal_strength",
                        "internal_toughness", "internal_dexterity", "variable_ai"):
                with self.subTest(key=key, value=bad):
                    state = make_state()
                    pet = state.pets[PetSlot(2)]
                    if key == "inventory":
                        item = state.inventory[InventorySlot(3)]
                        state.inventory[item.slot] = replace(item, template_id=ItemTemplateId(bad))
                    elif key == "variant":
                        pet = replace(pet, variant_id=EnemyVariantId(bad))
                    elif key == "template":
                        pet = replace(pet, template_id=PetTemplateId(bad))
                    elif key == "skill":
                        pet = replace(pet, skills=(replace(pet.skills[0], template_id=bad),))
                    else:
                        pet = replace(pet, growth=replace(pet.growth, **{key: bad}))
                    state.pets[pet.slot] = pet
                    with self.assertRaisesRegex(ValueError, "must be a JSON integer"):
                        encode_persistent_state(state)
            for cls in (InventorySlot, PetSlot):
                with self.subTest(slot=cls, value=bad), self.assertRaises(ValueError):
                    cls(bad)
            with self.assertRaises(ValueError):
                PersistentPlayerState(default_pet_slot=bad)

    def test_default_pet_slot_must_be_valid_or_null(self):
        payload = dump_persistent_state(make_state())
        payload["default_pet_slot"] = None
        self.assertIsNone(load_persistent_state(payload).default_pet_slot)

        payload = dump_persistent_state(make_state())
        payload["default_pet_slot"] = 5
        with self.assertRaisesRegex(ValueError, "pet slot"):
            load_persistent_state(payload)

    def test_default_pet_selection_cannot_point_to_an_empty_owned_slot(self):
        # Slot 1 is in the legal 0..4 range, but this roster owns only slot 2.
        state = make_state()
        state.default_pet_slot = PetSlot(1)
        with self.assertRaisesRegex(
            ValueError, "default pet slot must reference an owned pet"
        ):
            dump_persistent_state(state)
        with self.assertRaisesRegex(
            ValueError, "default pet slot must reference an owned pet"
        ):
            encode_persistent_state(state)

        payload = dump_persistent_state(make_state())
        payload["default_pet_slot"] = 1
        with self.assertRaisesRegex(
            ValueError, "default pet slot must reference an owned pet"
        ):
            load_persistent_state(payload)

        payload["pets"] = []
        payload["default_pet_slot"] = 2
        with self.assertRaisesRegex(
            ValueError, "default pet slot must reference an owned pet"
        ):
            decode_persistent_state(__import__("json").dumps(payload))

    def test_noninteger_owned_identity_and_growth_never_silently_coerce(self):
        # JSON bools, quoted integers and fractional numbers must not silently
        # select a different owned pet, item, skill, rank or growth stat.
        bad_locations = (
            ("inventory", "slot"),
            ("inventory", "template_id"),
            ("pets", "slot"),
            ("pets", "variant_id"),
            ("pets", "template_id"),
            ("skills", "template_id"),
            ("growth", "pet_rank"),
            ("growth", "alloc_point"),
            ("growth", "internal_vital"),
            ("growth", "internal_strength"),
            ("growth", "internal_toughness"),
            ("growth", "internal_dexterity"),
            ("growth", "variable_ai"),
            ("default", "default_pet_slot"),
        )
        for container, key in bad_locations:
            for bad in (True, "2", 2.75):
                with self.subTest(container=container, key=key, value=bad):
                    payload = dump_persistent_state(make_state())
                    if container == "inventory":
                        entry = payload["inventory"][0]
                    elif container == "pets":
                        entry = payload["pets"][0]
                    elif container == "skills":
                        entry = payload["pets"][0]["skills"][0]
                    elif container == "growth":
                        entry = payload["pets"][0]["growth"]
                    else:
                        entry = payload
                    entry[key] = bad
                    with self.assertRaisesRegex(ValueError, "must be a JSON integer"):
                        load_persistent_state(payload)

    def test_invalid_pet_identity_cannot_partially_replace_live_save(self):
        # The public restore entry point must remain transactional.
        domain = SinglePlayerHistoricalDomain()
        old = make_state()
        domain.persistent = old
        payload = dump_persistent_state(make_state())
        payload["pets"][0]["variant_id"] = 700.9
        with self.assertRaisesRegex(ValueError, "pet variant ID"):
            restore_domain_persistent_state(domain, payload)
        self.assertIs(domain.persistent, old)
        self.assertEqual(domain.persistent.pets[PetSlot(2)].variant_id, EnemyVariantId(700))

    def test_duplicate_slots_are_rejected(self):
        payload = dump_persistent_state(make_state())
        payload["inventory"] = payload["inventory"] * 2
        with self.assertRaises(ValueError):
            load_persistent_state(payload)

        payload = dump_persistent_state(make_state())
        payload["pets"] = payload["pets"] * 2
        with self.assertRaises(ValueError):
            load_persistent_state(payload)

    def test_runtime_identity_is_never_restored_as_persistent_identity(self):
        payload = dump_persistent_state(make_state())
        self.assertNotIn("runtime_object_id", payload["pets"][0])
        restored = load_persistent_state(payload)
        self.assertIsNone(restored.pets[PetSlot(2)].runtime_object_id)


if __name__ == "__main__":
    unittest.main()
