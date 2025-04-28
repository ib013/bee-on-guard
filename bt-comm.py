from bluedot.btcomm import BluetoothServer
from bluedot import BlueDot
from signal import pause
import time

bd = BlueDot(rows=2, cols=2)
bd[1,1].visible = False
bd.color = "#c0c0c0"
time.sleep(10)
bd[0,1].color='red'
pause()
