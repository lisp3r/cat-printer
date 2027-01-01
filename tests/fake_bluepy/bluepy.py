"""Replaces bluepy in the background process during tests.

Logs everything to $FAKE_PRINTER/log. The printer is "off" while the file
$FAKE_PRINTER/off exists.
"""
import os
from pathlib import Path


class btle:
    class BTLEException(Exception):
        pass

    class Peripheral:
        def __init__(self, deviceAddr):
            self.folder = Path(os.environ['FAKE_PRINTER'])
            self.waitForNotifications(0)
            self.log('connect ' + deviceAddr)

        def log(self, line):
            with open(self.folder / 'log', 'a') as log:
                log.write(line + '\n')

        def waitForNotifications(self, timeout):
            if (self.folder / 'off').exists():
                raise btle.BTLEException('printer is off')

        def setMTU(self, mtu):
            pass

        def writeCharacteristic(self, handle, data):
            self.waitForNotifications(0)
            self.log('write ' + data.hex())

        def disconnect(self):
            self.log('disconnect')
