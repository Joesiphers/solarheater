import time, ntptime
from machine import RTC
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
        ntptime.host = "au.pool.ntp.org"
        ntptime.settime()
        utc_now = time.time()
        offset = DST_OFFSET if is_australian_dst(time.localtime(utc_now + STD_OFFSET*3600)) else STD_OFFSET
        #print("offset", offset, )
        rtc = RTC()
        local_tm = time.localtime(utc_now + offset * 3600)
        rtc.datetime((local_tm[0], local_tm[1], local_tm[2], local_tm[6], local_tm[3], local_tm[4], local_tm[5], 0))
        return True
        #return time.localtime(utc_now + offset * 3600)
    except:
        return False # Return dummy if time not set

# get_local_time()
# 4. Convert seconds back to a date-time tuple
# local_tm = get_local_time()

# 5. Manually set the RTC to this local tuple
# RTC.datetime format: (year, month, day, weekday, hour, minute, second, subsecond)
# time.localtime format: (year, month, mday, hour, minute, second, weekday, yearday)

def show_time():

    # 1. Get the current time tuple from the machine
    # Tuple format: (year, month, day, hour, minute, second, weekday, yearday)
    time_now = time.localtime()

    # 2. Unpack the first 6 elements
    year, month, day, hour, minute, second = time_now[:6]

    # 3. Print in a normal human-readable format with leading zeros
    return (f" {year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}")
