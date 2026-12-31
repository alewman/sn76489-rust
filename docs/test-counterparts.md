<!-- SPDX-License-Identifier: MIT -->
# The reference's tests and their counterparts here

Every test function of sn76489-python's main as of December 2026 (later than this crate's pin,
`78ec1bf`: six functions of `test_state.py`, `test_manuals.py` and `test_provisional.py` and one
row of `test_community.py` came after it, and one test asks more), and the Rust test that asks the same. Both were read
side by side; a name alone is not taken for an answer. "None" says why. Test files are in
`tests/` of each repository.

## `test_capture.py`

| Python | Rust |
| --- | --- |
| `test_discrete_white_noise_is_kortinks_capture_by_its_hash` | `capture.rs`, the same name |
| `test_discrete_white_noise_is_kortinks_capture_bit_for_bit` | `capture.rs`, the same name (compares nothing where the capture was not fetched, as the reference's skips) |
| `test_the_capture_repeats_after_32767_bits_and_no_sooner` | `capture.rs`, the same name |
| `test_the_wikis_two_noise_files_are_the_same_capture` | `capture.rs`, the same name (compares nothing where the files are absent, as the reference's skips) |

## `test_community.py`

| Python | Rust |
| --- | --- |
| `test_maxims_worked_write_sequences` | `community.rs`, the same name |
| `test_maxims_table_of_tone0_after_each_byte` | `community.rs`, the same name; the last row, added there later: `edges.rs`: `test_maxims_table_of_tone0_after_each_byte_with_every_bit_set_before` |
| `test_a_latch_byte_alone_changes_the_pitch` | `community.rs`, the same name |
| `test_a_data_byte_reaches_the_attenuation_register` | `community.rs`, the same name |
| `test_a_data_byte_reaches_the_noise_register` | `community.rs`, the same name |
| `test_segas_white_noise_is_sixteen_stages_tapped_at_bits_0_and_3` | `community.rs`, the same name |
| `test_segas_white_noise_repeats_after_57337_shifts` | `community.rs`, the same name |
| `test_segas_periodic_noise_goes_round_sixteen_stages` | `community.rs`, the same name |
| `test_the_discrete_chips_periodic_noise_goes_round_fifteen_stages` | `community.rs`, the same name |
| `test_rewriting_the_same_noise_value_restarts_the_register` | `community.rs`, the same name |
| `test_segas_parts_start_silent_with_zeroed_registers` | `community.rs`, the same name |
| `test_the_discrete_chip_is_not_silent_at_power_on` | `community.rs`, the same name |
| `test_a_board_may_ask_the_discrete_chip_to_start_silent` | `community.rs`, the same name |
| `test_all_four_at_full_volume_with_the_same_tone_reach_four` | `community.rs`, the same name |

## `test_contract.py`

| Python | Rust |
| --- | --- |
| `test_the_names_api_md_lists_are_the_public_surface` | `contract.rs`, the same name: that each name exists is asked by the `use`; that there are no others is not (this crate exports more: the save-state record, `VARIANTS`, `variant`) |
| `test_the_default_variant_is_the_master_systems` | `contract.rs`, the same name |
| `test_one_pair_per_sixteen_input_clocks` | `contract.rs`, the same name |
| `test_levels_run_from_zero_to_four` | `contract.rs`, the same name |
| `test_any_split_of_a_run_gives_the_same_samples` | `contract.rs`, the same name |
| `test_state_is_plain_attributes_and_copies_out_and_back` | `contract.rs`, the same name |
| `test_an_instance_stays_under_pypys_eighty_attributes` | none: PyPy's limit on attributes does not exist for a Rust struct |
| `test_a_variant_is_a_frozen_value_of_plain_fields` | `contract.rs`, the same name |
| `test_the_logic_never_asks_which_variant_it_is` | `contract.rs`, the same name |
| `test_stereo_is_readable` | `contract.rs`, the same name |
| `test_write_test_exists_only_on_the_mega_drives_part` | `contract.rs`, the same name |
| `test_a_measured_volume_curve_is_a_table_a_board_passes_in` | `contract.rs`, the same name |

## `test_manuals.py`

| Python | Rust |
| --- | --- |
| `test_the_three_bit_address_field_reaches_all_eight_registers` | `manuals.rs`, the same name |
| `test_a_tone_takes_two_bytes_low_four_bits_then_high_six` | `manuals.rs`, the same name |
| `test_attenuation_and_noise_take_one_byte` | `manuals.rs`, the same name |
| `test_the_latched_register_persists_across_data_bytes` | `manuals.rs`, the same name |
| `test_the_note_table_has_its_51_rows` | `manuals.rs`, the same name |
| `test_every_row_of_the_game_gear_note_table` | `manuals.rs`, the same name |
| `test_all_three_tone_generators_follow_the_formula` | `manuals.rs`, the same name |
| `test_n_equals_one_is_the_top_note` | `manuals.rs`, the same name |
| `test_tones_have_a_fifty_percent_duty` | `manuals.rs`, the same name |
| `test_the_sixteen_attenuation_rows` | `manuals.rs`, the same name |
| `test_the_attenuator_weights_add` | `manuals.rs`, the same name |
| `test_the_four_channels_are_summed` | `manuals.rs`, the same name |
| `test_the_three_fixed_noise_rates` | `manuals.rs`, the same name |
| `test_noise_rate_three_shifts_once_per_cycle_of_the_third_tone` | `manuals.rs`, the same name |
| `test_noise_at_rate_three_changes_only_when_the_third_tone_does` | `manuals.rs`, the same name |
| `test_every_row_of_the_synchronous_noise_table` | `manuals.rs`, the same name |
| `test_synchronous_noise_is_one_pulse_in_sixteen` | `manuals.rs`, the same name |
| `test_the_discrete_chips_periodic_noise_is_one_pulse_in_fifteen` | `manuals.rs`, the same name |
| `test_a_noise_register_write_clears_the_shift_register` | `manuals.rs`, the same name |
| `test_each_stereo_bit_routes_one_channel_to_one_side` | `manuals.rs`, the same name |
| `test_with_every_stereo_bit_set_both_sides_are_the_same` | `edges.rs`, the same name |
| `test_the_stereo_register_is_all_ones_after_power_on` | `manuals.rs`, the same name |
| `test_the_other_parts_have_no_stereo_register` | `manuals.rs`, the same name |
| `test_the_game_gear_is_silent_after_power_on` | `manuals.rs`, the same name |
| `test_the_discrete_chip_holds_ready_low_for_about_32_clocks` | `manuals.rs`, the same name |

## `test_provisional.py`

| Python | Rust |
| --- | --- |
| `test_tone_value_zero_behaves_as_one_on_segas_parts` | `provisional.rs`, the same name |
| `test_sample_playback_sits_at_half_the_channels_volume` | `provisional.rs`, the same name |
| `test_tone_value_zero_is_a_period_of_1024_on_the_discrete_chip` | `provisional.rs`, the same name |
| `test_noise_at_rate_three_with_the_third_tone_at_zero_on_the_discrete_chip` | `provisional.rs`, the same name |
| `test_the_discrete_chip_powers_on_at_full_volume_with_a_low_tone` | `provisional.rs`, the same name |
| `test_the_first_tone_value_is_latched_at_power_on` | `provisional.rs`, the same name |
| `test_a_data_byte_reaches_every_register_on_the_discrete_chip_too` | `provisional.rs`, the same name |
| `test_the_mega_drives_test_override` | `provisional.rs`, the same name, for the left side; the right side, added there later, is asked by `closed_box.rs`: `closed_box_streams_match_the_reference_traces` |
| `test_only_bits_11_to_9_of_the_test_value_are_the_psgs` | `provisional.rs`, the same name |
| `test_a_new_tone_value_waits_for_the_next_reload` | `provisional.rs`, the same name |
| `test_the_set_bit_reaches_the_output_after_a_plain_registers_shifts` | `provisional.rs`, the same name |
| `test_noise_at_rate_three_shifts_when_the_third_tone_rises` | `provisional.rs`, the same name |
| `test_a_noise_write_does_not_restart_the_rate_divider` | `provisional.rs`, the same name |
| `test_the_fixed_rates_shift_when_the_dividers_output_rises` | `edges.rs`, the same name |
| `test_the_starting_state_no_source_describes` | `provisional.rs`, the same name |

## `test_state.py`

| Python | Rust |
| --- | --- |
| `test_a_loaded_chip_continues_as_the_one_never_interrupted` | `state.rs`, the same name |
| `test_the_state_is_plain_data_in_a_fixed_order` | `state.rs`, the same name |
| `test_every_attribute_is_saved_or_named_not_saved` | `state.rs`, the same name |
| `test_the_saved_lists_are_copies` | `state.rs`, the same name |
| `test_the_state_version_is_the_one_api_md_prints` | `edges.rs`, the same name (the constant; the state here is a record without a version) |
| `test_a_refused_version_is_named` | none: a state with another version cannot be built here (`PsgState` has no such field), nor a list in place of a state. Who reads a written state refuses it, as colecovision-rust's `load_psg` does |
| `test_loading_drops_the_levels_not_yet_taken` | `edges.rs`, the same name |
| `test_a_loaded_counter_at_zero_falls_due_alone` | `edges.rs`, the same name |
| `test_a_state_that_does_not_fit_is_refused_before_anything_changes` | `state.rs`, the same name, for another part's state; the other eight changes do not compile |

## `test_tms9919.py`

| Python | Rust |
| --- | --- |
| `test_both_names_are_one_part` | `tms9919.rs`, the same name |
| `test_a_tick_is_two_input_clocks` | `tms9919.rs`, the same name |
| `test_the_gpl_guides_formula` | `tms9919.rs`, the same name |
| `test_the_gpl_guides_range` | `tms9919.rs`, the same name |
| `test_the_schematics_two_parts_are_interchangeable` | `tms9919.rs`, the same name |
| `test_ready_lasts_as_long_as_the_discrete_chips` | `tms9919.rs`, the same name |
| `test_attenuation_as_the_gpl_guide_prints_it` | `tms9919.rs`, the same name |

86 test functions: 84 with a counterpart, 2 with none.

The reference's newest tests have no row yet: every byte, tick, port and saved state from random
states (`test_every_byte_from_any_state` and its fellows), which `digests.rs` asks at one remove by
comparing every part with the reference; the SN76496's, a part this crate does not have yet; and
those of the reference's own scripts.

## Tests here that no Python test asks

- `clock_by_clock.rs`: `every_part_in_every_clock`, `the_noise_comes_round` (a second model written
  from the specification; `test-sources.md`)
- `edges.rs`: `a_used_chip_is_reset_to_the_starting_state`
- `helpers_check.rs`: `rng_is_pythons_random`
- `save_state.rs`: `a_saved_chip_goes_on_as_the_original`, `an_unknown_part_name_is_refused`, `a_saved_chip_is_the_bytes_it_was_before_clocks_per_tick`
- `variants.rs`: `the_written_out_volume_table_is_pythons_formula`, `every_part_is_found_by_its_name`
