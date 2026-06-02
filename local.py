import time
#import math
#import ntptime
STD_OFFSET = 10 
DST_OFFSET = 11 
def is_australian_dst(t):
    year, month, mday, hour, _, _, wday, _ = t
    if month > 10 or month < 4: return True
    if month > 4 and month < 10: return False
    first_sun = 7 - (wday - mday + 7 + 1) % 7 + 1
    if month == 4: return mday < first_sun or (mday == first_sun and hour < 3)
    if month == 10: return mday > first_sun or (mday == first_sun and hour >= 2)

def get_local_time():
    try:
        utc_now = time.time()
        offset = DST_OFFSET if is_australian_dst(time.localtime(utc_now + STD_OFFSET*3600)) else STD_OFFSET
        return time.localtime(utc_now + offset * 3600)
    except:
        return (0,0,0,0,0,0,0,0) # Return dummy if time not set
