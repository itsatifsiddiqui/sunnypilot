from openpilot.cereal import custom
from opendbc.car import structs
from openpilot.selfdrive.selfdrived.events import Events, ET
from openpilot.sunnypilot.selfdrive.car.car_specific import CarSpecificEventsSP

EventNameSP = custom.OnroadEventSP.EventName


def test_byd_camera_unavailable():
  car_events_sp = CarSpecificEventsSP(structs.CarParams(brand='byd'), structs.CarParamsSP())
  CS = structs.CarState()

  events_sp = car_events_sp.update(CS, custom.CarStateSP.new_message(), Events())
  assert not events_sp.has(EventNameSP.cameraUnavailable)

  events_sp = car_events_sp.update(CS, custom.CarStateSP.new_message(cameraUnavailable=True), Events())
  assert events_sp.has(EventNameSP.cameraUnavailable)
  assert events_sp.contains(ET.IMMEDIATE_DISABLE)
  assert events_sp.contains(ET.NO_ENTRY)
