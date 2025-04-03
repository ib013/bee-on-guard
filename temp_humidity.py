import time
import datetime
import board
import adafruit_dht
from demo_opts import get_device
from luma.core.virtual import viewport
from luma.core.render import canvas

print ("Bismillah")

#sensor = adafruit_dht.DHT22(board.D4)

INTERVAL_BETWEEN_MEASUREMENT = 2.0
AVERAGE_MEASUREMENT_INTERVAL = 60 / INTERVAL_BETWEEN_MEASUREMENT

BASELINE_HUMIDITY = 32
BASELINE_TEMPERATURE = 71
HUMIDITY_REGION = 3
TEMPERATURE_REGION = 3

def measure():
    counter = 1 
    avg_temp_per_minute = 0
    avg_humidity_per_minute = 0
    # Loop forever
    while True:
        try:
            # Get temperature and humidity readings
            temperature_c = sensor.temperature
            temperature_f = temperature_c * (9 / 5) + 32
            humidity = sensor.humidity
            #print("Temp={0:0.1f}ºC, Temp={1:0.1f}ºF, Humidity={2:0.1f}, counter={3:d}".format(temperature_c, temperature_f, humidity, counter))
            avg_temp_per_minute = avg_temp_per_minute + temperature_f
            avg_humidity_per_minute = avg_humidity_per_minute + humidity
            
            if counter >= AVERAGE_MEASUREMENT_INTERVAL:
                now = datetime.datetime.now()
                # Calculate average values for every interval
                avg_temp_per_minute = avg_temp_per_minute / counter
                avg_humidity_per_minute = avg_humidity_per_minute / counter
                humidity_alert = "OK"
                temp_alert = "OK"
                color = "white"

                # Alert if above baseline values
                if abs(BASELINE_HUMIDITY - avg_humidity_per_minute) >= HUMIDITY_REGION:
                    humidity_alert = "Danger!"
                    color = "red"
                if abs(BASELINE_TEMPERATURE - avg_temp_per_minute) >= TEMPERATURE_REGION:
                    temp_alert = "Danger!"
                    color = "red"

                #disp_tmp = "{0}\nTemp / min = {1:0.1f}F\nHumidity / min = {2:0.1f}%Humidity:{3}\nTemp:{4}".format(now, avg_temp_per_minute, avg_humidity_per_minute, humidity_alert, temp_alert)
                disp_tmp = "{0}\n{1:0.1f}F / {2:0.1f}%\nHumidity:{3}\nTemp:{4}".format(now, avg_temp_per_minute, avg_humidity_per_minute, humidity_alert, temp_alert)
                print (disp_tmp)

                write_dht22_data_to_file(now, avg_temp_per_minute, avg_humidity_per_minute)

                device.clear()
                with canvas(device) as draw:
                    draw.text( (5, 5), disp_tmp, fill = color)

                counter = 0
                avg_temp_per_minute = 0
                avg_humidity_per_minute = 0
            counter = counter + 1
                
        except RuntimeError as error:
            # Errors happen fairly often, DHT's are hard to read, just keep going
            print(error.args[0])
            time.sleep(INTERVAL_BETWEEN_MEASUREMENT)
            continue
        except Exception as error:
            sensor.exit()
            raise error

        time.sleep(INTERVAL_BETWEEN_MEASUREMENT)

# Write data to CSV file
def write_dht22_data_to_file(filename, now, avg_temp, avg_humidity):
    with open('dht22-data.csv', "a") as file:
        line = "{0},{1:0.1f},{2:0.1f}".format(now, avg_temp, avg_humidity)
        file.write(line)
        file.write("\n")

if __name__ == "__main__":
    try:
        device = get_device()
        sensor = adafruit_dht.DHT22(board.D16)
        measure()
    except KeyboardInterrupt:
        pass
