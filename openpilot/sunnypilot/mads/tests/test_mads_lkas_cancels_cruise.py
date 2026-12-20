"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""

from openpilot.common.parameterized import parameterized

from openpilot.cereal import log, custom
from opendbc.car import structs
from openpilot.selfdrive.selfdrived.state import StateMachine
from openpilot.sunnypilot.mads.helpers import MadsSteeringModeOnBrake
from openpilot.sunnypilot.mads.tests.test_mads_steering_mode import make_car_state, make_mads
from openpilot.common.test import OpenpilotTestCase

State = custom.ModularAssistiveDrivingSystem.ModularAssistiveDrivingSystemState
OpenpilotState = log.SelfdriveState.OpenpilotState
ButtonType = structs.CarState.ButtonEvent.Type
EventName = log.OnroadEvent.EventName
EventNameSP = custom.OnroadEventSP.EventName


def press(button_type):
  cs = make_car_state(v_ego=20.0)
  cs.buttonEvents = [structs.CarState.ButtonEvent(type=button_type, pressed=True)]
  return cs


def make_drive(mocker, toggle, cruise_engaged):
  mads, sd = make_mads(mocker, MadsSteeringModeOnBrake.REMAIN_ACTIVE)
  mads.lkas_cancels_cruise = toggle
  mads.state_machine.state = State.enabled
  mads.enabled = True
  mads.active = True

  # real selfdrived state machine, so we see if cruise really drops
  sd.state_machine = StateMachine()
  mads.state_machine.ss_state_machine = sd.state_machine
  if cruise_engaged:
    sd.state_machine.state = OpenpilotState.enabled
  sd.enabled = cruise_engaged
  return mads, sd


def step(mads, sd, cs):
  # same order as SelfdriveD.step(): events, selfdrived state machine, then MADS
  mads.cancel_cruise_on_lkas(cs)
  sd.enabled, _ = sd.state_machine.update(sd.events)
  mads.update(cs)


class TestMadsLkasCancelsCruise(OpenpilotTestCase):
  def test_toggle_off_keeps_cruise(self, mocker):
    mads, sd = make_drive(mocker, toggle=False, cruise_engaged=True)
    step(mads, sd, press(ButtonType.lkas))

    assert not sd.events.has(EventName.buttonCancel)
    assert sd.enabled
    assert sd.events_sp.has(EventNameSP.manualSteeringRequired)
    assert mads.state_machine.state == State.disabled

  def test_toggle_on_drops_steering_and_cruise(self, mocker):
    mads, sd = make_drive(mocker, toggle=True, cruise_engaged=True)
    step(mads, sd, press(ButtonType.lkas))

    assert not sd.enabled
    assert sd.state_machine.state == OpenpilotState.disabled
    assert sd.events_sp.has(EventNameSP.lkasDisable)
    assert mads.state_machine.state == State.disabled

  def test_toggle_on_steering_only_drops_steering(self, mocker):
    mads, sd = make_drive(mocker, toggle=True, cruise_engaged=False)
    step(mads, sd, press(ButtonType.lkas))

    assert not sd.events.has(EventName.buttonCancel)
    assert sd.events_sp.has(EventNameSP.lkasDisable)
    assert mads.state_machine.state == State.disabled

  def test_toggle_on_lkas_release_does_nothing(self, mocker):
    mads, sd = make_drive(mocker, toggle=True, cruise_engaged=True)
    cs = make_car_state(v_ego=20.0)
    cs.buttonEvents = [structs.CarState.ButtonEvent(type=ButtonType.lkas, pressed=False)]
    step(mads, sd, cs)

    assert sd.enabled
    assert mads.state_machine.state == State.enabled

  @parameterized.expand([ButtonType.accelCruise, ButtonType.decelCruise, ButtonType.resumeCruise, ButtonType.setCruise],
                         names=["button_type"])
  def test_toggle_on_set_res_does_not_cancel(self, mocker, button_type):
    mads, sd = make_drive(mocker, toggle=True, cruise_engaged=True)
    step(mads, sd, press(button_type))

    assert not sd.events.has(EventName.buttonCancel)
    assert sd.enabled
    assert mads.state_machine.state == State.enabled

  def test_toggle_on_set_engages_both(self, mocker):
    mads, sd = make_drive(mocker, toggle=True, cruise_engaged=False)
    mads.unified_engagement_mode = True
    mads.state_machine.state = State.disabled
    mads.enabled = mads.active = False
    sd.events.add(EventName.pcmEnable)
    step(mads, sd, press(ButtonType.decelCruise))

    assert not sd.events.has(EventName.buttonCancel)
    assert sd.enabled
    assert mads.state_machine.state == State.enabled

  def test_read_params(self, mocker):
    mads, sd = make_drive(mocker, toggle=False, cruise_engaged=True)
    sd.params.get_bool.side_effect = lambda k: k == "MadsLkasCancelsCruise"
    mads.read_params()
    assert mads.lkas_cancels_cruise
