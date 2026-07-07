import time#  machine
from config import state

# Setup Pin 5 (Relay)
#relay = machine.Pin(5, machine.Pin.OUT, value=0)

def is_time_to_heat():
    try:
        # 1. Get current local time (Assumes NTP has already synced)
        # localtime returns (yr, mo, mday, hr, min, sec, wday, yday)
        now = time.localtime(time.time())
        current_minutes = (now[3] * 60) + now[4]

        # 2. Parse "HH:MM" strings from your states.py
        # Example: "11:30" becomes (11 * 60) + 30 = 690 minutes
        timers=  state["heating_time"].split(",")
        for t in timers:
            parts=t.strip().split("-")
            if len(parts) != 2:
                continue
            #print ("processing time", t, parts)
            start_h, start_m = map(int, parts[0].split(":"))

            stop_h, stop_m = map(int, parts[1].split(":"))
        
            start_minutes = (start_h * 60) + start_m
            stop_minutes = (stop_h * 60) + stop_m
            #print ("start time is:",start_h, start_m, now, current_minutes)
            
            # 3. Check if current time is within range
            if start_minutes <= current_minutes < stop_minutes:
                return True
        
        return False
    except Exception as e:
        print("Time calculation error:", e)
        return False

#print (is_time_to_heat())
#