"""
This script in the main monitoring and analysis program for Bee On Guard
It initializes the DHT22 and HX711 modules and continously reads the sensor data and writes to a CSV file
This script also perform handles alerting the user when readings deviate from baselines with a configured tolerance region.
A multi variate analysis table is also implemented to check for complex hive conditions

File: bee_on_guard.py
Author: Mohammad Ibrahim Riaz

"""
import time
import sys
import signal
import datetime
import board
import adafruit_dht
from demo_opts import get_device
from luma.core.virtual import viewport
from luma.core.render import canvas
import RPi.GPIO as GPIO
from hx711 import HX711
from pathlib import Path
from PIL import ImageFont
from statistics import StatisticsError

from bluedot.btcomm import BluetoothServer
from bluedot import BlueDot
from signal import pause


print ("Bismillah")

GPIO.setmode(GPIO.BCM)
hx = HX711(dout_pin=13, pd_sck_pin=5)

BASELINE_HUMIDITY = 60
BASELINE_TEMPERATURE = 71
BASELINE_WEIGHT = 875
HUMIDITY_REGION = 3
TEMPERATURE_REGION = 3
WEIGHT_REGION = 250

bd = BlueDot(rows=2, cols=3)
bd.color = "gray"
bd[1,0].visible = False
bd[0,1].visible = False
bd[2,1].visible = False


def initialize_scale_with_known_weight():
    """
    This method callibrates the scale with a scaling ratio.
    Every load cell has a scaling factor that we need to initalize.
    """
    hx.zero()

    input ('Place known weight')
    reading = hx.get_data_mean(readings = 100)

    print ('Callibrating reading {0}'.format(reading))

    known_wt = 1250 # Grams

    ratio = reading / known_wt

    print ('Ratio {0}'.format(ratio))

    hx.set_scale_ratio(ratio)

def initialize_scale(ratio):
    """
    This method callibrates the scale with a scaling ratio that has been pre-determined
    Every load cell has a scaling factor that we need to initalize.
    """
    hx.zero()

    hx.set_scale_ratio(ratio)

def read_weight():
    """
    Reads the weight from hx711 module and rounds to 2 decimal places. 
    Also resets to 0 if the sensor reads negative value
    """
    weight = hx.get_weight_mean()
    if weight < 0:
        weight = 0
    return round(weight, 2)


def measure(measurement_interval, window_interval):
    """
    This is the main measurement method. This method runs a forever loop 
    and measures the sensor values 
    every measurement_interval seconds and 
    computes the average per window_interval
    """
    counter = 1 
    previous_avg_temp_per_window = 0
    previous_avg_humidity_per_window = 0
    previous_avg_weight_per_window = 0
    avg_temp_per_window = 0
    avg_humidity_per_window = 0
    avg_weight_per_window = 0
    print ('Measurement interval {0}, window_interval {1}'.format(measurement_interval, window_interval))
    virtual = viewport(device, width=device.width, height=768)
    font = make_font("code2000.ttf", 24)
    while True:
        try:
            now =  datetime.datetime.now()   
            temperature_c = sensor.temperature
            temperature_f = temperature_c * (9 / 5) + 32
            humidity = sensor.humidity
            weight = read_weight()

            print ('{3} - t: {0}, h: {1}, w: {2}'.format(temperature_f, humidity, weight, now))

            avg_temp_per_window = avg_temp_per_window + temperature_f
            avg_humidity_per_window = avg_humidity_per_window + humidity
            avg_weight_per_window = avg_weight_per_window + weight

            if counter % window_interval == 0:

                avg_temp_per_window = avg_temp_per_window / window_interval
                avg_humidity_per_window = avg_humidity_per_window / window_interval
                avg_weight_per_window = avg_weight_per_window / window_interval
                
                msg = 'Curr T {0}f, H {1}i%, W: {2}g'.format(avg_temp_per_window, avg_humidity_per_window, avg_weight_per_window)
                prev_msg = 'Prev T {0}f, H {1}i%, W: {2}g'.format(previous_avg_temp_per_window, 
                                                             previous_avg_humidity_per_window, previous_avg_weight_per_window)
                #print (msg)
                #print (prev_msg)
                error_code = analyze_beehive_conditions(
                    BASELINE_TEMPERATURE, avg_temp_per_window,
                    BASELINE_HUMIDITY, avg_humidity_per_window,
                    BASELINE_WEIGHT, avg_weight_per_window)

                health_score = get_health_score(
                    BASELINE_TEMPERATURE, avg_temp_per_window,
                    BASELINE_HUMIDITY, avg_humidity_per_window,
                    BASELINE_WEIGHT, avg_weight_per_window)

                write_sensor_data_to_file('bog-sensor-data.csv', now, avg_temp_per_window, avg_humidity_per_window, avg_weight_per_window, error_code, health_score)
                sensor_display = "{0} \u00B0 F | {1} % | {2} Kg".format(
                        round(avg_temp_per_window, 1), 
                        round(avg_humidity_per_window, 0),
                        round( (avg_weight_per_window / 1000), 1)
                )
                symbol = "\u2764"
                if health_score != 100:
                    #symbol = "\u203C"
                    symbol = "\u26A0"
                with canvas(virtual) as draw:
                    draw.text( (5, 0), sensor_display, fill = 'red')
                    draw.text( (25, 9), error_code, fill = 'red', font = font)
                    draw.text( (25, 35), "{0} {1}".format(int(health_score), symbol), fill = 'red', font = font)

                previous_avg_temp_per_window = avg_temp_per_window
                previous_avg_humidity_per_window = avg_humidity_per_window
                previous_avg_weight_per_window = avg_weight_per_window

                # Reset running averages
                avg_temp_per_window = 0
                avg_humidity_per_window = 0
                avg_weight_per_window = 0

                #Reset the counter
                counter = 0

            counter = counter + 1
                
        except RuntimeError as error:
            # Errors happen fairly often, DHT's are hard to read, just keep going
            print(error.args[0])
            time.sleep(measurement_interval)
            continue
        except StatisticsError as error:
            print (error.args[0])
            time.sleep(measurement_interval)
            continue
        except Exception as error:
            sensor.exit()
            raise error

        time.sleep(measurement_interval)
	
def display_on_bd(temp_same, humidity_same, weight_same):
	#print ('display_on_bd: {0},{1},{2}'.format(temp_same, humidity_same, weight_same))
	
	if temp_same:
		bd[0,0].color = "gray"
	else:
		bd[0,0].color = "red"
	
	if humidity_same:
		bd[2,0].color = "gray"
	else:
		bd[2,0].color = "red"
	
	if weight_same:
		bd[1,1].color = "gray"
	else:
		bd[1,1].color = "red"

def analyze_beehive_conditions(previous_temp, current_temp,
                           previous_humidity, current_humidity,
                           previous_weight, current_weight):


    temp_increasing = (current_temp - previous_temp) > TEMPERATURE_REGION
    temp_decreasing = (previous_temp - current_temp) > 0 and abs(current_temp - previous_temp) > TEMPERATURE_REGION
    temp_same = not temp_increasing and not temp_decreasing

    humidity_increasing = (current_humidity - previous_humidity) > HUMIDITY_REGION
    humidity_decreasing = (previous_humidity - current_humidity) > 0 and abs(current_humidity - previous_humidity) > HUMIDITY_REGION
    humidity_same = not humidity_increasing and not humidity_decreasing

    weight_increasing = (current_weight - previous_weight) > WEIGHT_REGION
    weight_decreasing = (previous_weight - current_weight) > 0 and abs(current_weight - previous_weight) > WEIGHT_REGION
    weight_same = not weight_increasing and not weight_decreasing
    
    display_on_bd(temp_same, humidity_same, weight_same)

    #print ('Analyze.1 - T {0}, H {1}, W {2}'.format(temp_increasing, humidity_increasing, weight_increasing))
    #print ('Analyze.2 - T {0}, H {1}, W {2}'.format(temp_decreasing, humidity_decreasing, weight_decreasing))
    #print ('Analyze.3 - T {0}, H {1}, W {2}'.format(temp_same, humidity_same, weight_same))
	
    # Check all possible combinations
    if temp_same and humidity_same and weight_same:
        return "OK"

    elif temp_increasing and humidity_decreasing and weight_increasing: 
        return "EC-001"

    elif temp_increasing and humidity_decreasing and weight_decreasing:
        return "EC-002"

    elif temp_decreasing and humidity_increasing and weight_increasing:
        return "EC-003"

    elif temp_decreasing and humidity_increasing and weight_decreasing:
        return "EC-004"

    elif temp_increasing and humidity_increasing and weight_increasing:
        return "EC-005"

    elif temp_increasing and humidity_increasing and weight_decreasing:
        return "EC-006"

    elif temp_decreasing and humidity_decreasing and weight_increasing:
        return "EC-007"

    elif temp_decreasing and humidity_decreasing and weight_decreasing:
        return "EC-008"

    # Extended conditions
    elif temp_same and humidity_decreasing and weight_decreasing:
        return "EC-009"

    elif temp_same and humidity_decreasing and weight_increasing:
        return "EC-010"

    elif temp_same and humidity_increasing and weight_decreasing:
        return "EC-011"

    elif temp_same and humidity_increasing and weight_increasing:
        return "EC-012"


    elif humidity_same and temp_decreasing and weight_decreasing:
        return "EC-015"

    elif humidity_same and temp_decreasing and weight_increasing:
        return "EC-016"

    elif humidity_same and temp_increasing and weight_decreasing:
        return "EC-013"

    elif humidity_same and temp_increasing and weight_increasing:
        return "EC-014"


    elif weight_same and temp_increasing and humidity_decreasing:
        return "EC-017"

    elif weight_same and temp_increasing and humidity_increasing:
        return "EC-018"

    elif weight_same and temp_decreasing and humidity_decreasing:
        return "EC-019"

    elif weight_same and temp_decreasing and humidity_increasing:
        return "EC-020"


    # Only 1 parameter changes
    elif humidity_same and temp_increasing and weight_same:
        return "EC-22"
    elif humidity_same and temp_decreasing and weight_same:
        return "EC-23"

    elif temp_same and humidity_increasing and weight_same:
        return "EC-24"
    elif temp_same and humidity_decreasing and weight_same:
        return "EC-25"

    elif weight_increasing and humidity_same and temp_same:
        return "EC-26"
    elif weight_decreasing and humidity_same and temp_same:
        return "EC-27"


    # Fallback (should never reach this point as all combinations are covered)
    return "EC-999"

def get_error_description(error_code):
    """
    Maps error codes to descriptive strings about beehive conditions.
    
    Parameters:
    - error_code: String containing the error code (EC-XXX)
    
    Returns:
    - description: String describing the impact on the beehive
    """

    error_map = {
        "EC-001": "Potential honey production increase with risk of dehydration; bees may be collecting nectar but environment is becoming too dry",
        "EC-002": "High stress condition; bees likely abandoning hive or dying due to heat and dryness; possible disease or pest issue",
        "EC-003": "Typical autumn/fall condition; bees likely storing honey for winter while weather cools and becomes more humid",
        "EC-004": "Potential disease condition (like chalkbrood); cool, damp conditions with population decline",
        "EC-005": "Summer nectar flow; warm, humid conditions ideal for nectar collection and honey production",
        "EC-006": "Heat stress with excessive humidity; bees expending energy on cooling rather than foraging; potential swarming preparation",
        "EC-007": "Unusual condition; might indicate bees consuming stored honey during dry winter or artificial feeding",
        "EC-008": "Winter dearth or colony collapse; harsh conditions with population decline and low food stores",
        
        # Stable temperature combinations
        "EC-009": "Stable temperature with declining humidity and weight; possible summer dearth with colony consuming stores while still maintaining thermal regulation; monitor for need to feed",
        "EC-010": "Colony collecting nectar during a dry spell; bees managing to regulate humidity despite challenging conditions; good productivity indicator",
        "EC-011": "Increasing external humidity while hive weight decreases; possible indication of nectar processing or honey ripening; also could indicate disease risk in humid conditions",
        "EC-012": "Stable temperature with increasing humidity and weight; ideal conditions indicating strong nectar flow with colony effectively regulating internal conditions",
        
        # Stable humidity combinations
        "EC-013": "Rising temperature without humidity changes but decreasing weight; bees likely consuming resources to cool the colony; possible heat stress",
        "EC-014": "Temperature rising with stable humidity and increasing weight; controlled nectar collection during warming trend; good colony management",
        "EC-015": "Cooling temperatures with stable humidity but decreasing weight; transitional period (fall to winter) with reduced activity",
        "EC-016": "Temperature decreasing while maintaining humidity with increasing weight; likely fall feeding or late season nectar flow",
        
        # Stable weight combinations
        "EC-017": "Rising temperature and decreasing humidity with stable weight; balanced nectar collection and consumption; colony working but using resources simultaneously",
        "EC-018": "Warming with increasing humidity while weight remains stable; potential swarm preparation or balanced foraging/consumption during humid conditions",
        "EC-019": "Cooling with decreasing humidity while weight remains stable; stable autumn/winter cluster with good resource management",
        "EC-020": "Decreasing temperature with increasing humidity but stable weight; approaching winter conditions with colony appropriately clustered; moisture risk should be monitored",
        
        # Complete stability
        "OK": "All parameters stable; colony in equilibrium; typically indicates healthy maintenance conditions during moderate weather",
        
        # One parameter changing scenarios
        "EC-022": "Only temperature rising; indicates external heating requiring colony cooling efforts; may precede other changes",
        "EC-023": "Only temperature decreasing; typical of approaching evening or weather front; colony beginning to cluster",
        "EC-024": "Only humidity increasing; potential rain or weather system approaching; monitor for moisture issues",
        "EC-025": "Only humidity decreasing; drying conditions that may require water source nearby; bees likely ventilating",
        "EC-026": "Only weight increasing; indicates nectar/pollen influx or feeding without environmental changes; excellent productivity",
        "EC-027": "Only weight decreasing; consumption of stores during stable conditions; may indicate brood rearing or gradual winter consumption",
        
        # Fallback
        "EC-999": "Unknown condition"
    }
    
    return error_map.get(error_code, "Error code not recognized")


def get_health_score(previous_temp, current_temp,
                           previous_humidity, current_humidity,
                           previous_weight, current_weight):
    temp_diff = abs(previous_temp - current_temp)
    humidity_diff = abs(previous_humidity - current_humidity)
    weight_diff = abs(previous_weight - current_weight)

    percent_change = 0
    if (temp_diff > TEMPERATURE_REGION):
        percent_change = percent_change + get_percent_difference(previous_temp, current_temp)
        print ("t_c {0}".format(percent_change))

    if (humidity_diff > HUMIDITY_REGION):
        percent_change = percent_change + get_percent_difference(previous_humidity, current_humidity)
        print ("h_c {0}".format(percent_change))

    if (weight_diff > WEIGHT_REGION):
        percent_change = percent_change + get_percent_difference(previous_weight, current_weight)
        print ("w_c {0}".format(percent_change))

    health_score = abs(100 - round(percent_change/ 3 , 0))
    print ('Score - {0}, {1}, {2}, {3}, {4}'.format(temp_diff, humidity_diff, 
                                                  weight_diff, percent_change, health_score))
    return round(health_score, 0)

def get_percent_difference(measured_value, baseline_value):
    if baseline_value == 0:
        baseline_value = measured_value

    if measured_value == baseline_value:
        return 0
    try:
        return round((abs(measured_value - baseline_value) / baseline_value) * 100.0, 0)
    except ZeroDivisionError:
        return 100 

def write_sensor_data_to_file(filename, now, avg_temp, avg_humidity, avg_weight, error_code,health_score):
    with open(filename, "a") as file:
        line = "{0},{1:0.1f},{2:0.1f},{3:0.1f},{4},{5}".format(now, avg_temp, avg_humidity, avg_weight, error_code,health_score)
        file.write(line)
        file.write("\n")

def make_font(name, size):
    font_path = str(Path(__file__).resolve().parent.joinpath('fonts', name))
    return ImageFont.truetype(font_path, size)

def strike(text):
    result = ''
    for c in text:
        result = result + c + '\u0336'
    return result

def signal_handler(sig, frame):
    print(f"Signal {sig} received. Exiting...")
    sensor.exit()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)    

if __name__ == "__main__":
    try:
        # Initialize the scale
        initialize_scale(201.8352)
        #initialize_scale_with_known_weight()

        # Initialize the display
        device = get_device()

        # Initialize the DHT22 sensor
        sensor = adafruit_dht.DHT22(board.D16)

        # Start measuring
        measure(measurement_interval = 5, window_interval = 10 / 5)


    except KeyboardInterrupt:
        pass
