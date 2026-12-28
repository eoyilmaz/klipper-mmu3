; park the nozzle away from the build area
; to prevent any problems in MMU_UNLOAD to damage the printed parts.
G1 X214 Y248 F{travel_speed * 0.5 * 60}

; Unload filament
MMU_UNLOAD

; wipe again
WIPE_NOZZLE

{if max_layer_z < max_print_height}
G1 Z{z_offset+min(max_layer_z+2, max_print_height)} F600 ; Move print head up
{endif}
G1 X214 Y248 F{travel_speed * 0.5 * 60} ; present print
{if max_layer_z < max_print_height-10}G1 Z{z_offset+min(max_layer_z+5, max_print_height-10)} F600 ; Move print head further up{endif}

SET_SKEW CLEAR=1
;PROBE_EDDY_NG_SET_TAP_OFFSET VALUE=0
BED_MESH_CLEAR

M140 S0 ; turn off heatbed
M104 S0 ; turn off temperature
M107 ; turn off fan
M84 ; disable motors
MMU_MOTORS_OFF ; disable the MMU steppers

MMU_PRINT_END STATE=complete ; end the MMU print job

; turn off the LEDs after 1 minute, OctoEverywhere takes a photo when the print
; finishes
UPDATE_DELAYED_GCODE ID=LEDS_OFF DURATION=60
