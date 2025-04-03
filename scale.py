import time
import datetime
import RPi.GPIO as GPIO                # import GPIO
from hx711 import HX711                # import the class HX711
from demo_opts import get_device
from luma.core.virtual import viewport
from luma.core.render import canvas

GPIO.setmode(GPIO.BCM)                 # set GPIO pin mode to BCM numbering
hx = HX711(dout_pin=13, pd_sck_pin=5)

INTERVAL_BETWEEN_MEASUREMENT = 2.0
AVERAGE_MEASUREMENT_INTERVAL = 10 / INTERVAL_BETWEEN_MEASUREMENT

def measure():
    hx.zero()

    input ('Place known weight')
    reading = hx.get_data_mean(readings = 100)

    print ('Callibrating reading {0}'.format(reading))

    known_wt = 1250 # Grams

    ratio = reading / known_wt

    print ('Ratio {0}'.format(ratio))

    hx.set_scale_ratio(ratio)

    weight = 0
    weight_avg = 0
    prev_weight_avg = hx.get_weight_mean()
    counter = 1
    while True:
        weight = 0
        now = datetime.datetime.now()
        weight = hx.get_weight_mean() 
        if weight < 0:
            weight = 0
        display_alert = ('Weight {0} g'.format(round(weight, 2)))
        
        weight_avg = round(weight_avg + weight, 2)

        device.clear()
        is_alert = False
        #if (counter > AVERAGE_MEASUREMENT_INTERVAL):
        if (counter % 5 == 0):
            weight_avg = round(weight_avg / counter, 2)
            percent_difference = get_change(prev_weight_avg, weight_avg)

            display_alert = ('Average weight {0} g, percent change {1}'.format(weight_avg, percent_difference))
        

            if (abs(percent_difference) >= 15): 
                display_alert = 'DANGER {0} Percent change in weight'.format(percent_difference)
                is_alert = True

            write_weight_data_to_file(now, weight, prev_weight_avg, is_alert)
            counter = 0
            prev_weight_avg = weight_avg
            weight_avg = 0

        with canvas(device) as draw:
            draw.text( (5, 5), display_alert, fill = 'red')

        print ('{0}, c: {1} wa: {2}, pwa: {3}'.format(display_alert, counter, weight_avg, prev_weight_avg))
        counter = counter + 1
        time.sleep(INTERVAL_BETWEEN_MEASUREMENT)

def get_change(current, previous):
    if current == previous:
        return 100.0
    try:
        return round((abs(current - previous) / previous) * 100.0)
    except ZeroDivisionError:
        return 0


def write_weight_data_to_file(now, wt, average_wt, alert):
    with open('weight-data.csv', "a") as file:
        line = "{0},{1:0.1f},{2:0.1f},{3}".format(now, wt, average_wt, alert)
        file.write(line)
        file.write("\n")

if __name__ == "__main__":
    try:
        device = get_device()
        measure()
    except KeyboardInterrupt:
        pass

