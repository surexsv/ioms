from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.roles import ROLE_ENGINEER, ROLE_TECHNICIAN
from ofc_network.models import OfcCable, OfcEnclosure, OfcPole, build_enclosure_code
from ofc_network.services import next_infocl_number


User = get_user_model()


class OfcEnclosureCaptureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='ofc_tech', password='x', role=ROLE_TECHNICIAN,
        )
        self.pole = OfcPole.objects.create(pole_number='P-100', created_by=self.user)

    def test_enclosure_code_last_five(self):
        code = build_enclosure_code('INFOCL00001', 'Kaloor', 'Banerji')
        self.assertEqual(code, 'INFOCLKALBAN00001')

    def test_infocl_numbering(self):
        n1 = next_infocl_number()
        self.assertTrue(n1.startswith('INFOCL'))
        OfcEnclosure.objects.create(
            enclosure_number=n1, pole=self.pole, area='Kaloor', road='Banerji',
            created_by=self.user,
        )
        n2 = next_infocl_number()
        self.assertNotEqual(n1, n2)

    def test_progressive_save_and_ofc_later(self):
        enc = OfcEnclosure.objects.create(
            enclosure_number='INFOCL00007',
            pole=self.pole,
            area='Edappally',
            road='NH Bypass',
            status='PARTIAL',
            created_by=self.user,
        )
        self.assertEqual(enc.enclosure_code, 'INFOCLEDANHB00007')
        cable = OfcCable.objects.create(cable_number='OFC-1', fiber_count=4, created_by=self.user)
        self.assertEqual(cable.cores.count(), 4)
        self.assertEqual(cable.cores.get(core_number=1).colour_name, 'Blue')

    def test_mobile_pages(self):
        self.client.login(username='ofc_tech', password='x')
        for url in ('/ofc-network/', '/ofc-network/enclosures/', '/ofc-network/enclosures/add/'):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
        r = self.client.post('/ofc-network/enclosures/add/', {
            'enclosure_number': '',
            'pole': self.pole.pk,
            'area': 'Kaloor',
            'road': 'Banerji',
            'enclosure_type': 'JOINT',
            'status': 'PARTIAL',
            'latitude': '9.9312000',
            'longitude': '76.2673000',
            'landmark': 'Near metro',
            'remarks': '',
        })
        self.assertEqual(r.status_code, 302)
        enc = OfcEnclosure.objects.latest('pk')
        self.assertTrue(enc.enclosure_number.startswith('INFOCL'))
        self.assertEqual(enc.enclosure_code, build_enclosure_code(enc.enclosure_number, 'Kaloor', 'Banerji'))
