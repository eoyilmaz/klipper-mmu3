END_PRINT
{if filament_type[current_extruder] == "ASA" or filament_type[current_extruder] == "ABS"}
    SET_FAN_SPEED FAN=exhaust_fan SPEED=0.05
    SET_FAN_SPEED FAN=internal_scrubbers SPEED=1
    ;wait for 10 minutes before fully activating exhaust fan
   UPDATE_DELAYED_GCODE ID=FULL_BLAST_EXHAUST_FAN DURATION=600
{elsif filament_type[current_extruder] == "PLA" or filament_type[current_extruder] == "PETG"}
   SET_FAN_SPEED FAN=exhaust_fan SPEED=0
   SET_FAN_SPEED FAN=internal_scrubbers SPEED=0
{endif}
; and stop the fans after 1 hour
UPDATE_DELAYED_GCODE ID=STOP_FUME_EXTRACTION DURATION=1800

; turn off the LEDs after 1 minute, OctoEverywhere takes a photo when the print
; finishes
UPDATE_DELAYED_GCODE ID=LEDS_OFF DURATION=60
