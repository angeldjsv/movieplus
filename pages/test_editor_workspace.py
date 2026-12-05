from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import Pelicula
from . import poster_provider


def sample_poster():
    content = BytesIO()
    Image.new('RGB', (600, 900), '#326043').save(content, format='PNG')
    return SimpleUploadedFile('poster.png', content.getvalue(), content_type='image/png')


@override_settings(TMDB_READ_ACCESS_TOKEN='')
class WorkspaceTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        config = override_settings(MEDIA_ROOT=directory.name)
        config.enable()
        self.addCleanup(config.disable)
        self.editor = get_user_model().objects.create_superuser('editor', password='Test-only-password-214!')
        self.movie = Pelicula.objects.create(titulo='Test Movie', anio_lanzamiento=2024, genero='drama',
            director='Test Director', descripcion='Preserve this synopsis')
        self.data = {'titulo': 'New Movie', 'anio_lanzamiento': 2024, 'genero': 'drama',
                     'director': 'New Director', 'descripcion': 'New synopsis'}

    def test_editorial_views_deny_regular_users_and_redirect_anonymous(self):
        paths = [reverse('editor_dashboard'), reverse('editor_add'), reverse('editor_import'),
                 reverse('editor_edit', args=[self.movie.pk]), reverse('editor_posters', args=[self.movie.pk])]
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(get_user_model().objects.create_user('ordinary'))
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(reverse('editor_posters', args=[self.movie.pk]), {'tmdb_id': '1'}).status_code, 403)

    def test_branded_dashboard_filter_and_form(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse('editor_dashboard'), {'poster': 'missing', 'q': 'Test'})
        self.assertContains(response, 'Tu catálogo, bajo control.')
        self.assertContains(response, 'Test Movie')
        self.assertEqual(response.context['missing'], 1)
        self.assertContains(self.client.get(reverse('editor_edit', args=[self.movie.pk])), '600 × 900')
        self.assertContains(self.client.get(reverse('editor_add')), 'poster-preview')

    def test_create_and_edit_with_manual_poster(self):
        self.client.force_login(self.editor)
        response = self.client.post(reverse('editor_add'), {**self.data, 'imagen': sample_poster()})
        created = Pelicula.objects.get(titulo='New Movie')
        self.assertRedirects(response, reverse('editor_edit', args=[created.pk]))
        self.assertTrue(created.imagen.storage.exists(created.imagen.name))
        response = self.client.post(reverse('editor_edit', args=[created.pk]), {**self.data, 'descripcion': 'Edited synopsis'})
        self.assertEqual(response.status_code, 302)
        created.refresh_from_db()
        self.assertEqual(created.descripcion, 'Edited synopsis')

    def test_disabled_provider_and_invalid_post_preserve_movie(self):
        self.client.force_login(self.editor)
        url = reverse('editor_posters', args=[self.movie.pk])
        self.assertContains(self.client.get(url), 'La conexión todavía no está activada')
        self.assertContains(self.client.post(url, {'tmdb_id': 'invalid'}), 'Selecciona una película válida')
        self.assertContains(self.client.post(url, {'tmdb_id': '1'}), 'todavía no está configurada')
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.imagen)

    def test_external_selection_is_separate_get_and_post(self):
        self.client.force_login(self.editor)
        url = reverse('editor_posters', args=[self.movie.pk])
        with override_settings(TMDB_READ_ACCESS_TOKEN='test-token'), patch('pages.poster_provider.search', return_value=[
            {'id': 123, 'title': 'Matching Movie', 'year': '2024', 'url': 'https://image.tmdb.org/t/p/w500/abc.jpg'}
        ]) as search, patch('pages.poster_provider.download', return_value=sample_poster()) as download:
            self.assertContains(self.client.get(url, {'buscar': '1'}), 'Matching Movie')
            download.assert_not_called()
            self.assertFalse(Pelicula.objects.get(pk=self.movie.pk).imagen)
            self.assertEqual(self.client.post(url, {'tmdb_id': '123'}).status_code, 302)
            download.assert_called_once_with(123)
        self.movie.refresh_from_db()
        self.assertTrue(self.movie.imagen)
        self.assertEqual(self.movie.descripcion, 'Preserve this synopsis')
        self.assertEqual(self.movie.titulo, 'Test Movie')

    def test_failed_download_and_invalid_image_leave_poster_unchanged(self):
        self.client.force_login(self.editor)
        url = reverse('editor_posters', args=[self.movie.pk])
        for output in [poster_provider.PosterError('Connection failed'), SimpleUploadedFile('fake.jpg', b'not image bytes')]:
            kwargs = {'side_effect': output} if isinstance(output, Exception) else {'return_value': output}
            with patch('pages.poster_provider.download', **kwargs):
                self.assertEqual(self.client.post(url, {'tmdb_id': '123'}).status_code, 200)
                self.assertFalse(Pelicula.objects.get(pk=self.movie.pk).imagen)

    def test_invalid_external_image_paths_are_rejected(self):
        for path in ['https://evil.invalid/x.jpg', '//evil.invalid/x.jpg', '/../x.jpg', '/x.svg', None]:
            with self.assertRaises(poster_provider.PosterError):
                poster_provider.image_url(path)
        self.assertEqual(poster_provider.image_url('/valid_123.jpg'), 'https://image.tmdb.org/t/p/w500/valid_123.jpg')

    def test_csv_import_is_available_in_branded_workspace(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse('editor_import'))
        self.assertContains(response, 'Importar películas por CSV')
        self.assertContains(response, 'site-main')
        self.assertNotContains(response, 'Django administration')
