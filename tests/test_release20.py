"""Independent RF fixtures through frame integrity and bounded message fields."""
import hashlib,json,tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
import numpy as np
from rfatlas.decoders import DecoderInput,run_decoder
from rfatlas.packet import AX25AFSK1200Decoder,parsed_ax25
from rfatlas.rds import RDSDecoder
from rfatlas.messages import summarize_messages
from rfatlas.entities import private_result
from rfatlas.demodulation import demodulate
from tests.test_packet import frame,afsk_iq
from tests.test_rds import fixture_bits,fixture_iq


class Release20Tests(unittest.TestCase):
    def test_bounded_nonlinear_model_inference_and_checksum(self):
        from rfatlas import ai
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'model.json'
            model=dict(schema=1,algorithm=ai.NONLINEAR_VERSION,families=ai.FAMILIES,modulations=ai.MODULATIONS,
                mean=[0]*28,scale=[1]*28,projection=np.zeros((28,64)).tolist(),projection_bias=[0]*64,
                family_weights=np.zeros((93,5)).tolist(),modulation_weights=np.zeros((93,14)).tolist(),
                reject_score=.65,reject_margin=.15,score_temperature=.2)
            model['family_weights'][-1][1]=1;model['modulation_weights'][-1][7]=1
            def save():
                raw=json.dumps(model).encode();path.write_bytes(raw);path.with_suffix('.sha256').write_text(hashlib.sha256(raw).hexdigest())
            save()
            with patch.object(ai,'vector',return_value=np.zeros(28)):
                result=ai.infer(dict(features={'samples':4096},adc_amplitude_p95_counts=30),dict(sample_rate=48000),path)
                self.assertEqual(result['model_version'],ai.NONLINEAR_VERSION)
                self.assertEqual(result['predicted_modulation'],'2FSK');self.assertFalse(result['protocol_verified'])
                result=ai.infer(dict(features={'samples':4096},adc_amplitude_p95_counts=1),dict(sample_rate=48000),path)
                self.assertEqual(result['predicted_family'],'UNKNOWN')
                self.assertIn('INSUFFICIENT_ADC_COUNTS',result['rejection_reasons'])
            model['projection'][0].pop();save()
            with self.assertRaises(ValueError):ai.load_model(path)

    def messages(self,decoder,iq,rate,frequency):
        digest=hashlib.sha256(np.asarray(iq,dtype='<c8').tobytes()).hexdigest()
        attempt=run_decoder(decoder,DecoderInput(iq,rate,frequency,source_sha256=digest))
        return summarize_messages(dict(source_sha256=digest,attempts=[attempt]))

    def test_aprs_numeric_iq_to_message_and_retention(self):
        data=frame(b'T#017,001,099,255,073,123,01101001COMMENT EXCLUDED')
        for rate,offset in ((48000,700),(250000,-900)):
            messages=self.messages(AX25AFSK1200Decoder(),afsk_iq(data,rate=rate,carrier=offset),rate,145000000)
            self.assertEqual(len(messages),1)
            fields=messages[0]['fields']
            self.assertEqual(fields['application'],'APRS_NUMERIC_TELEMETRY')
            self.assertEqual(fields['telemetry_sequence'],17)
            self.assertEqual(fields['analog_channel_3'],255)
            self.assertEqual(fields['digital_channels'],'01101001')
            self.assertNotIn('COMMENT',str(fields))
            safe=private_result(dict(messages=messages))['messages'][0]
            self.assertEqual(safe['fields'],{});self.assertNotIn('raw_hex',safe)
        damaged=bytearray(data);damaged[-1]^=1
        for iq in (afsk_iq(bytes(damaged)),afsk_iq(data)[:4500],np.ones(16000,complex)):
            self.assertEqual(self.messages(AX25AFSK1200Decoder(),iq,48000,145000000),[])

    def test_aprs_unsupported_payload_never_becomes_application_text(self):
        for payload in (b'T#017,001,099,256,073,123,01101001',b'T#MIC199,000,255,073,123,01101001',b'>arbitrary text'):
            fields=parsed_ax25(frame(payload))
            self.assertNotIn('application',fields)
            self.assertNotIn('text',fields)
        bad=bytearray(frame(b'T#017,001,099,255,073,123,01101001'));bad[-1]^=1
        with self.assertRaises(ValueError):parsed_ax25(bytes(bad))

    def test_rds_iq_to_program_service_message_and_crc_negative(self):
        iq=fixture_iq(fixture_bits())
        messages=self.messages(RDSDecoder(),iq,228000,98000000)
        self.assertTrue(messages)
        self.assertEqual(messages[0]['fields']['program_service'],'TESTDEMO')
        self.assertTrue(all(m['checksum_valid'] and m['sync_valid'] for m in messages))
        damaged=fixture_bits();damaged[::104]^=1
        rng=np.random.default_rng(2001)
        for x in (fixture_iq(damaged),iq[:4096],rng.normal(size=100000)+1j*rng.normal(size=100000)):
            self.assertEqual(self.messages(RDSDecoder(),x,228000,98000000),[])

    def test_soft_bits_timing_provenance_and_clock_drift(self):
        rate=48000;baud=1200;actual=baud*1.002
        states=np.random.default_rng(2002).integers(0,2,1600)
        index=np.minimum((np.arange(round(len(states)*rate/actual))*actual/rate).astype(int),len(states)-1)
        iq=.3*(2*states[index]-1).astype(complex)
        plain=demodulate(iq,rate,'BPSK',baud,max_symbols=1500)
        searched=demodulate(iq,rate,'BPSK',baud,max_symbols=1500,baud_tolerance_ppm=2000)
        self.assertLess(searched['normalized_decision_error'],plain['normalized_decision_error']/2)
        self.assertEqual(searched['clock_offset_hypothesis_ppm'],2000)
        bits=searched['recovered_bits'];hard=np.array(bits['hard_bits']);soft=np.array(bits['signed_relative_margins'])
        self.assertEqual(len(hard),len(soft));self.assertTrue(np.all((soft>=0)==hard.astype(bool)))
        self.assertTrue(np.all(np.diff(bits['symbol_center_source_samples'])>0))
        self.assertEqual(bits['source_prefix_sha256'],searched['source_prefix_sha256'])
        self.assertFalse(searched['protocol_verified'])
        self.assertNotIn('recovered_bits',private_result(dict(demodulation_candidates=[searched]))['demodulation_candidates'][0])

    def test_gaussian_frequency_pulse_recovery_without_protocol_claims(self):
        from scipy.ndimage import gaussian_filter1d
        for mode in ('GFSK','GMSK'):
            for bt in (.3,.5,.7):
                rng=np.random.default_rng(2021);states=rng.integers(0,2,400);rate=96000;baud=2400
                frequency=gaussian_filter1d(np.repeat(2*states-1,40).astype(float),np.sqrt(np.log(2))/(2*np.pi*bt)*40)
                deviation=baud/4 if mode=='GMSK' else baud*.8
                iq=.3*np.exp(2j*np.pi*np.cumsum(frequency*deviation+370)/rate)
                iq+=.0005*(rng.normal(size=len(iq))+1j*rng.normal(size=len(iq)))
                result=demodulate(iq,rate,mode,baud,frequency_offset_hz=370)
                recovered=np.array(result['symbols']);n=min(len(recovered),len(states))-3
                self.assertLess(np.mean(recovered[3:n]!=states[3:n]),.02,(mode,bt))
                self.assertFalse(result['protocol_verified'])
