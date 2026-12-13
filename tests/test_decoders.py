import json
import unittest
from pathlib import Path
from openpulse.decoders import *
from openpulse.protocol.identifiers import decode_identifier_list, unique_identifiers
from openpulse.protocol.protobuf import varint_field, message_field
from openpulse.exceptions import DecodeError, IdentifierMismatchError, ProtocolError, UnsupportedCommandError
from openpulse.models import SemanticStatus

def capture(name):
    r=json.loads((Path(__file__).parent/'fixtures'/name).read_text(encoding='utf-8-sig'))
    assert r['response_complete']
    return bytes.fromhex(r['response_payload_hex'])

def ids(): return decode_identifier_list(capture('apricot_fitness_ids_report.json'))
def ident(t): return max((x for x in ids() if x.fitness_type==t),key=lambda x:x.timestamp)
F={0:'activity',2:'heart_rate',5:'blood_oxygen',7:'pressure',11:'standing',12:'activity_duration'}
def payload(t): return capture('apricot_'+F[t]+'_report.json')
def record(t): return decode_response(payload(t),113,ident(t))
class DecoderTests(unittest.TestCase):
    def test_device(self):
        x=decode_response(capture('device_info_capture.json'),32)
        self.assertEqual((x.firmware_version,x.equipment_id,x.serial_number,x.battery.percentage),('1.3.3','30006','10005',14))
    def test_battery(self):
        x=decode_response(capture('apricot_battery_report.json'),33)
        self.assertEqual((x.percentage,x.charge_state_raw,x.charge_state_verified),(14,2,False))
    def test_ids(self): self.assertEqual((len(ids()),len(unique_identifiers(ids()))),(18,14))
    def test_activity(self):
        x=record(0); self.assertEqual((x.total_steps,x.distance_raw,x.calories_raw,x.steps.sample_count,x.steps.values[13]),(11,8,0,24,11))
    def test_unknown_units(self): self.assertEqual((record(0).distance.unit,record(0).calories.unit),(None,None))
    def test_hr(self):
        x=record(2); self.assertEqual((x.series.sample_count,x.series.frequency_raw,x.has_nonzero_samples,x.series.nonzero_average),(288,5,False,None))
    def test_oxygen(self):
        x=record(5); self.assertEqual((x.sample_count,x.samples[0].value_raw,int(x.samples[0].timestamp.timestamp())),(1,97,1797149485))
    def test_stress(self):
        x=record(7); self.assertEqual((x.sample_count,x.samples[0].value_raw,x.samples[0].unit),(1,26,None))
    def test_standing(self):
        x=record(11); self.assertEqual((x.series.sample_count,x.series.raw_total,x.series.unit),(24,0,None))
    def test_duration(self):
        x=record(12); self.assertEqual((x.series.sample_count,x.series.raw_total,x.series.unit),(24,0,None))
    def test_registry(self): self.assertEqual(set(FITNESS_DECODERS),set(F))
    def test_registry_ids(self): self.assertEqual(len(decode_response(capture('apricot_fitness_ids_report.json'),112)),18)
    def test_all_records(self):
        for t in F:
            with self.subTest(t=t):
                x=record(t); self.assertEqual(x.identifier,ident(t)); self.assertEqual(x.raw_payload,payload(t)); json.dumps(x.to_dict())
    def test_wrong_command(self):
        with self.assertRaises(DecodeError): decode_battery(capture('device_info_capture.json'))
    def test_wrong_category(self):
        with self.assertRaises(IdentifierMismatchError): decode_daily_activity(payload(0),ident(2))
    def test_wrong_date(self):
        older=min((x for x in ids() if x.fitness_type==0),key=lambda x:x.timestamp)
        with self.assertRaises(IdentifierMismatchError): decode_daily_activity(payload(0),older)
    def test_missing_identifier(self):
        with self.assertRaises(ProtocolError): decode_fitness_record(payload(0),None)
    def test_blocked(self):
        with self.assertRaises(UnsupportedCommandError): decode_response(varint_field(1,115),115)
    def test_truncated(self):
        with self.assertRaises(DecodeError): decode_daily_activity(payload(0)[:-1])
    def test_invalid_battery(self):
        with self.assertRaises(DecodeError): decode_battery(varint_field(1,33)+message_field(4,message_field(2,varint_field(1,101)+varint_field(2,2))))
    def test_odd_length(self):
        with self.assertRaises(DecodeError): decode_daily_activity(varint_field(1,113)+message_field(9,message_field(4,message_field(1,ident(0).raw)+varint_field(2,60)+message_field(3,b'\x01'))))
    def test_zero_frequency(self):
        with self.assertRaises(DecodeError): decode_daily_activity(varint_field(1,113)+message_field(9,message_field(4,message_field(1,ident(0).raw)+varint_field(2,0)+message_field(3,b'\x00\x01'))))
    def test_semantics(self): self.assertEqual(record(5).samples[0].semantic_status,SemanticStatus.CANDIDATE)
    def test_raw_sample(self): self.assertEqual(record(5).samples[0].raw,bytes.fromhex('08 ad a6 f9 d8 06 10 61'))
    def test_unexpected_identifier(self):
        with self.assertRaises(ProtocolError): decode_response(capture('apricot_battery_report.json'),33,ident(0))
    def test_registry_immutable(self):
        with self.assertRaises(TypeError): FITNESS_DECODERS[99]=decode_battery
    def test_direct_device(self): self.assertEqual(decode_device_info(capture('device_info_capture.json')).firmware_version,'1.3.3')
    def test_direct_battery(self): self.assertEqual(decode_battery(capture('apricot_battery_report.json')).percentage,14)
