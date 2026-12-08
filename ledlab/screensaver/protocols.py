"""Wayland protocol tables: every request and event with its wire signature, in
opcode order.

Read out of the libraries of a desktop that runs these (libwayland-client 0.24,
Mutter 50.1, Mesa 26.0), so the numbers are the ones that compositor speaks.
A signature lists the arguments: i int, u unsigned, f fixed-point, s string,
o object, n new object, a array, h file descriptor; a leading number is the
version the message appeared in and ? marks an argument that may be null.
"""

INTERFACES = {
    'wl_display': {
        'version': 1,
        'requests': [('sync', 'n'), ('get_registry', 'n')],
        'events': [('error', 'ous'), ('delete_id', 'u')],
    },
    'wl_registry': {
        'version': 1,
        'requests': [('bind', 'usun')],
        'events': [('global', 'usu'), ('global_remove', 'u')],
    },
    'wl_compositor': {
        'version': 6,
        'requests': [('create_surface', 'n'), ('create_region', 'n')],
        'events': [],
    },
    'wl_surface': {
        'version': 6,
        'requests': [('destroy', ''), ('attach', '?oii'), ('damage', 'iiii'), ('frame', 'n'), ('set_opaque_region', '?o'), ('set_input_region', '?o'), ('commit', ''), ('set_buffer_transform', '2i'), ('set_buffer_scale', '3i'), ('damage_buffer', '4iiii'), ('offset', '5ii')],
        'events': [('enter', 'o'), ('leave', 'o'), ('preferred_buffer_scale', '6i'), ('preferred_buffer_transform', '6u')],
    },
    'wl_region': {
        'version': 1,
        'requests': [('destroy', ''), ('add', 'iiii'), ('subtract', 'iiii')],
        'events': [],
    },
    'wl_callback': {
        'version': 1,
        'requests': [],
        'events': [('done', 'u')],
    },
    'wl_seat': {
        'version': 10,
        'requests': [('get_pointer', 'n'), ('get_keyboard', 'n'), ('get_touch', 'n'), ('release', '5')],
        'events': [('capabilities', 'u'), ('name', '2s')],
    },
    'wl_keyboard': {
        'version': 10,
        'requests': [('release', '3')],
        'events': [('keymap', 'uhu'), ('enter', 'uoa'), ('leave', 'uo'), ('key', 'uuuu'), ('modifiers', 'uuuuu'), ('repeat_info', '4ii')],
    },
    'wl_pointer': {
        'version': 10,
        'requests': [('set_cursor', 'u?oii'), ('release', '3')],
        'events': [('enter', 'uoff'), ('leave', 'uo'), ('motion', 'uff'), ('button', 'uuuu'), ('axis', 'uuf'), ('frame', '5'), ('axis_source', '5u'), ('axis_stop', '5uu'), ('axis_discrete', '5ui'), ('axis_value120', '8ui'), ('axis_relative_direction', '9uu')],
    },
    'wl_buffer': {
        'version': 1,
        'requests': [('destroy', '')],
        'events': [('release', '')],
    },
    'wl_output': {
        'version': 4,
        'requests': [('release', '3')],
        'events': [('geometry', 'iiiiissi'), ('mode', 'uiii'), ('done', '2'), ('scale', '2i'), ('name', '4s'), ('description', '4s')],
    },
    'xdg_wm_base': {
        'version': 7,
        'requests': [('destroy', ''), ('create_positioner', 'n'), ('get_xdg_surface', 'no'), ('pong', 'u')],
        'events': [('ping', 'u')],
    },
    'xdg_surface': {
        'version': 7,
        'requests': [('destroy', ''), ('get_toplevel', 'n'), ('get_popup', 'n?oo'), ('set_window_geometry', 'iiii'), ('ack_configure', 'u')],
        'events': [('configure', 'u')],
    },
    'xdg_toplevel': {
        'version': 7,
        'requests': [('destroy', ''), ('set_parent', '?o'), ('set_title', 's'), ('set_app_id', 's'), ('show_window_menu', 'ouii'), ('move', 'ou'), ('resize', 'ouu'), ('set_max_size', 'ii'), ('set_min_size', 'ii'), ('set_maximized', ''), ('unset_maximized', ''), ('set_fullscreen', '?o'), ('unset_fullscreen', ''), ('set_minimized', '')],
        'events': [('configure', 'iia'), ('close', ''), ('configure_bounds', '4ii'), ('wm_capabilities', '5a')],
    },
    'zwp_linux_dmabuf_v1': {
        'version': 5,
        'requests': [('destroy', ''), ('create_params', 'n'), ('get_default_feedback', '4n'), ('get_surface_feedback', '4no')],
        'events': [('format', 'u'), ('modifier', '3uuu')],
    },
    'zwp_linux_buffer_params_v1': {
        'version': 5,
        'requests': [('destroy', ''), ('add', 'huuuuu'), ('create', 'iiuu'), ('create_immed', '2niiuu')],
        'events': [('created', 'n'), ('failed', '')],
    },
    'zwp_linux_dmabuf_feedback_v1': {
        'version': 5,
        'requests': [('destroy', '')],
        'events': [('done', ''), ('format_table', 'hu'), ('main_device', 'a'), ('tranche_done', ''), ('tranche_target_device', 'a'), ('tranche_formats', 'a'), ('tranche_flags', 'u')],
    },
    'wp_viewporter': {
        'version': 1,
        'requests': [('destroy', ''), ('get_viewport', 'no')],
        'events': [],
    },
    'wp_viewport': {
        'version': 1,
        'requests': [('destroy', ''), ('set_source', 'ffff'), ('set_destination', 'ii')],
        'events': [],
    },
    'wp_presentation': {
        'version': 2,
        'requests': [('destroy', ''), ('feedback', 'on')],
        'events': [('clock_id', 'u')],
    },
    'wp_presentation_feedback': {
        'version': 2,
        'requests': [],
        'events': [('sync_output', 'o'), ('presented', 'uuuuuuu'), ('discarded', '')],
    },
    'wp_color_manager_v1': {
        'version': 2,
        'requests': [('destroy', ''), ('get_output', 'no'), ('get_surface', 'no'), ('get_surface_feedback', 'no'), ('create_icc_creator', 'n'), ('create_parametric_creator', 'n'), ('create_windows_scrgb', 'n'), ('get_image_description', '2no')],
        'events': [('supported_intent', 'u'), ('supported_feature', 'u'), ('supported_tf_named', 'u'), ('supported_primaries_named', 'u'), ('done', '')],
    },
    'wp_color_management_output_v1': {
        'version': 2,
        'requests': [('destroy', ''), ('get_image_description', 'n')],
        'events': [('image_description_changed', '')],
    },
    'wp_color_management_surface_v1': {
        'version': 2,
        'requests': [('destroy', ''), ('set_image_description', 'ou'), ('unset_image_description', '')],
        'events': [],
    },
    'wp_color_management_surface_feedback_v1': {
        'version': 2,
        'requests': [('destroy', ''), ('get_preferred', 'n'), ('get_preferred_parametric', 'n')],
        'events': [('preferred_changed', 'u'), ('preferred_changed2', '2uu')],
    },
    'wp_image_description_v1': {
        'version': 2,
        'requests': [('destroy', ''), ('get_information', 'n')],
        'events': [('failed', 'us'), ('ready', 'u'), ('ready2', '2uu')],
    },
    'wp_image_description_info_v1': {
        'version': 2,
        'requests': [],
        'events': [('done', ''), ('icc_file', 'hu'), ('primaries', 'iiiiiiii'), ('primaries_named', 'u'), ('tf_power', 'u'), ('tf_named', 'u'), ('luminances', 'uuu'), ('target_primaries', 'iiiiiiii'), ('target_luminance', 'uu'), ('target_max_cll', 'u'), ('target_max_fall', 'u')],
    },
    'wp_image_description_creator_params_v1': {
        'version': 2,
        'requests': [('create', 'n'), ('set_tf_named', 'u'), ('set_tf_power', 'u'), ('set_primaries_named', 'u'), ('set_primaries', 'iiiiiiii'), ('set_luminances', 'uuu'), ('set_mastering_display_primaries', 'iiiiiiii'), ('set_mastering_luminance', 'uu'), ('set_max_cll', 'u'), ('set_max_fall', 'u')],
        'events': [],
    },
    'wp_fractional_scale_manager_v1': {
        'version': 1,
        'requests': [('destroy', ''), ('get_fractional_scale', 'no')],
        'events': [],
    },
    'wp_fractional_scale_v1': {
        'version': 1,
        'requests': [('destroy', '')],
        'events': [('preferred_scale', 'u')],
    },
    # the six below: read out of Mutter 50.1 the same way (the hold, window.py)
    'zwp_keyboard_shortcuts_inhibit_manager_v1': {
        'version': 1,
        'requests': [('destroy', ''), ('inhibit_shortcuts', 'noo')],
        'events': [],
    },
    'zwp_keyboard_shortcuts_inhibitor_v1': {
        'version': 1,
        'requests': [('destroy', '')],
        'events': [('active', ''), ('inactive', '')],
    },
    'zwp_pointer_constraints_v1': {
        'version': 1,
        'requests': [('destroy', ''), ('lock_pointer', 'noo?ou'), ('confine_pointer', 'noo?ou')],
        'events': [],
    },
    'zwp_locked_pointer_v1': {
        'version': 1,
        'requests': [('destroy', ''), ('set_cursor_position_hint', 'ff'), ('set_region', '?o')],
        'events': [('locked', ''), ('unlocked', '')],
    },
    'gtk_shell1': {
        'version': 7,
        'requests': [('get_gtk_surface', 'no'), ('set_startup_id', '?s'), ('system_bell', '?o'), ('notify_launch', '3s')],
        'events': [('capabilities', 'u')],
    },
    'gtk_surface1': {
        'version': 7,
        'requests': [('set_dbus_properties', '?s?s?s?s?s?s'), ('set_modal', ''), ('unset_modal', ''), ('present', 'u'), ('request_focus', '3?s'), ('release', '4'), ('titlebar_gesture', '5uou'), ('set_a11y_properties', '7ss')],
        'events': [('configure', 'a'), ('configure_edges', '2a')],
    },
}
