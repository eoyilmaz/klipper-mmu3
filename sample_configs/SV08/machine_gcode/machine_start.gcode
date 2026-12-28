UPDATE_DELAYED_GCODE ID=FULL_BLAST_EXHAUST_FAN DURATION=0
UPDATE_DELAYED_GCODE ID=STOP_FUME_EXTRACTION DURATION=0
UPDATE_DELAYED_GCODE ID=LEDS_OFF DURATION=0 ; cancel the delayed turn off of the previous print
SET_LED LED=main_led WHITE=1
SET_LED LED="toolhead_led" RED=1 GREEN=1 BLUE=1 SYNC=0 TRANSMIT=1

G28
G90
G1 X0 F9000
G1 Y20
G1 Z5 F600
G1 Y2 F9000
START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single] HEATSOAK=1
G90
G1 X0 F9000
G1 Y20
G1 Z5 F600
G1 Y2 F9000
M400
G90
M83
M140 S[bed_temperature_initial_layer_single] ;set bed temp
M104 S[nozzle_temperature_initial_layer] ;set extruder temp
M190 S[bed_temperature_initial_layer_single] ;wait for bed temp
M109 S[nozzle_temperature_initial_layer];wait for extruder temp

; Adjust internal scrubber fan speeds according to the material
SET_FAN_SPEED FAN=internal_scrubbers SPEED=1
{if filament_type[current_extruder] == "ASA" or filament_type[current_extruder] == "ABS"}
SET_FAN_SPEED FAN=exhaust_fan SPEED=0.05
{elsif filament_type[current_extruder] == "PLA" or filament_type[current_extruder] == "PETG"}
SET_FAN_SPEED FAN=exhaust_fan SPEED=1
{endif}

G1 Z0.6 F600
G1 E25 F300
G4 P1000
G1 E-0.200 Z5.600 F600
G1 X88.000 F9000
G1 Z0.600 F600
G1 X175.000 E20.88 F1800
G1 X262.000 E13.92 F1800
G1 Y3 E0.16 F1800
G1 X175.000 E13.92 F1800
G1 X88.000 E20.88 F1800
G1 Y4 E0.24 F1800
G1 X175.000 E20.88 F1800
G1 X262.000 E13.92 F1800
G1 E-0.200 Z1.600 F600
M400
