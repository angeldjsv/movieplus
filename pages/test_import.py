from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .catalog_import import preview_csv, apply_rows
from .models import Pelicula

HEADER = 'titulo,anio_lanzamiento,director,genero,descripcion\n'
ROW = 'Import Test,2024,Test Director,drama,A synopsis\n'


class ImportTests(TestCase):
    def test_preview_does_not_write_and_repeat_import_skips(self):
        rows, skipped, errors = preview_csv((HEADER + ROW + ROW).encode())
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(skipped), 1)
        self.assertFalse(errors)
        self.assertFalse(Pelicula.objects.exists())
        self.assertEqual(apply_rows(rows), 1)
        self.assertEqual(apply_rows(rows), 0)
        self.assertEqual(Pelicula.objects.count(), 1)

    def test_invalid_rows_and_bad_headers(self):
        for value in ['nope', '99999']:
            rows, skipped, errors = preview_csv((HEADER + ROW.replace('2024', value)).encode())
            self.assertFalse(rows)
            self.assertTrue(errors)
        with self.assertRaises(ValueError):
            preview_csv(b'wrong,header\n')
        with self.assertRaises(ValueError):
            preview_csv(b'x' * (512 * 1024 + 1))
        with self.assertRaises(ValueError):
            preview_csv((HEADER + ROW * 201).encode())

    def test_utf8_bom_and_semicolon_csv(self):
        rows, skipped, errors = preview_csv(('\ufeff' + (HEADER + ROW).replace(',', ';')).encode())
        self.assertEqual(len(rows), 1)
        self.assertFalse(errors)

    def test_transaction_rolls_back_all_rows_on_invalid_confirmation_data(self):
        rows, _, _ = preview_csv((HEADER + ROW).encode())
        with self.assertRaises(ValueError):
            apply_rows(rows + [{**rows[0], 'titulo': 'Invalid', 'genero': 'does-not-exist'}])
        self.assertFalse(Pelicula.objects.exists())

    def test_editor_preview_confirmation_permissions_and_tampering(self):
        editor = get_user_model().objects.create_user('editor', is_staff=True)
        self.client.force_login(editor)
        url = reverse('admin:pages_pelicula_import_csv')
        self.assertEqual(self.client.get(url).status_code, 403)
        editor.user_permissions.add(Permission.objects.get(codename='add_pelicula'))
        response = self.client.post(url, {'csv': SimpleUploadedFile('movies.csv', (HEADER + ROW).encode())})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Pelicula.objects.exists())
        token = response.context['token']
        self.assertContains(self.client.post(url, {'confirmation': token + 'tampered'}), 'no es válida')
        self.assertFalse(Pelicula.objects.exists())
        self.assertEqual(self.client.post(url, {'confirmation': token}).status_code, 302)
        self.assertEqual(Pelicula.objects.count(), 1)
        self.assertEqual(self.client.post(url, {'confirmation': token}).status_code, 302)
        self.assertEqual(Pelicula.objects.count(), 1)

    def test_discovery_and_rating_form(self):
        response = self.client.get(reverse('descubrir'))
        self.assertContains(response, 'Una puerta a cada género')
        self.assertContains(response, 'Estrenos más recientes')
        movie = Pelicula.objects.create(titulo='Test', descripcion='Test')
        self.client.force_login(get_user_model().objects.create_user('reviewer'))
        response = self.client.get(reverse('crear_review', args=[movie.pk]))
        self.assertContains(response, 'star-rating.js')
        self.assertContains(response, 'data-star-rating')
        response = self.client.post(reverse('crear_review', args=[movie.pk]), {'rating': '', 'comentario': 'Test'})
        self.assertContains(response, 'role="alert"')
