from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Avg, Count
from django.test import TestCase, override_settings
from django.urls import reverse

from .admin_forms import PeliculaAdminForm
from .models import Pelicula, Review


def poster(width=600, height=900, fmt='PNG'):
    buffer = BytesIO()
    Image.new('RGB', (width, height), '#437451').save(buffer, format=fmt)
    return SimpleUploadedFile('poster.' + fmt.lower(), buffer.getvalue())


class EditorialTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        settings = override_settings(MEDIA_ROOT=self.directory.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.data = dict(titulo='Editorial Test', anio_lanzamiento=2024,
                         director='Director', genero='drama', descripcion='A synopsis.')

    def test_valid_poster_and_missing_optional_poster(self):
        for uploads in ({'imagen': poster()}, {}):
            form = PeliculaAdminForm(self.data, uploads)
            self.assertTrue(form.is_valid(), form.errors)

    def test_wrong_dimensions_formats_and_corrupt_images(self):
        for upload in [poster(900, 600), poster(200, 300), poster(fmt='GIF'),
                       SimpleUploadedFile('fake.png', b'not an image')]:
            with self.subTest(name=upload.name):
                form = PeliculaAdminForm(self.data, {'imagen': upload})
                self.assertFalse(form.is_valid())
                self.assertIn('imagen', form.errors)

    def test_file_size_limit(self):
        upload = poster()
        upload.size = 6 * 1024 * 1024
        form = PeliculaAdminForm(self.data, {'imagen': upload})
        self.assertFalse(form.is_valid())
        self.assertIn('5 MB', str(form.errors))

    def test_portrait_other_ratio_is_allowed(self):
        form = PeliculaAdminForm(self.data, {'imagen': poster(600, 1000)})
        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_check_and_editing_same_record(self):
        movie = Pelicula.objects.create(**self.data)
        duplicate = {**self.data, 'titulo': '  editorial    TEST  '}
        self.assertFalse(PeliculaAdminForm(duplicate).is_valid())
        self.assertTrue(PeliculaAdminForm(self.data, instance=movie).is_valid())
        self.assertTrue(PeliculaAdminForm({**self.data, 'anio_lanzamiento': 2023}).is_valid())

    def test_existing_small_poster_can_still_be_edited(self):
        movie = Pelicula.objects.create(**self.data, imagen=poster(100, 150))
        form = PeliculaAdminForm(self.data, instance=movie)
        self.assertTrue(form.is_valid(), form.errors)

    def test_editor_has_guidance_and_regular_user_cannot_manage_catalogue(self):
        user = get_user_model().objects.create_user('editor', is_staff=True)
        user.user_permissions.add(*Permission.objects.filter(content_type__app_label='pages'))
        self.client.force_login(user)
        response = self.client.get(reverse('admin:pages_pelicula_add'))
        self.assertContains(response, '600 × 900')
        self.assertContains(response, 'poster-preview')
        self.assertContains(response, 'admin-poster.js')
        self.assertNotContains(response, 'name="puntuacion"')
        Pelicula.objects.create(**self.data)
        self.assertContains(self.client.get(reverse('admin:pages_pelicula_changelist'), {'q': 'Editorial'}), 'Editorial Test')
        user.is_staff = False
        user.save()
        self.assertEqual(self.client.get(reverse('admin:pages_pelicula_add')).status_code, 302)

    def test_profile_only_lists_own_reviews(self):
        movie = Pelicula.objects.create(**self.data)
        owner = get_user_model().objects.create_user('owner')
        other = get_user_model().objects.create_user('other')
        Review.objects.create(pelicula=movie, user=owner, rating=4, comentario='My private draft thought')
        Review.objects.create(pelicula=movie, user=other, rating=3, comentario='Other author text')
        self.client.force_login(owner)
        response = self.client.get(reverse('my_profile'))
        self.assertContains(response, 'My private draft thought')
        self.assertNotContains(response, 'Other author text')

    def test_catalogue_annotations_do_not_query_per_card(self):
        Pelicula.objects.create(**self.data)
        movies = list(Pelicula.objects.annotate(_rating=Avg('reviews__rating'), _review_count=Count('reviews')))
        with self.assertNumQueries(0):
            for movie in movies:
                self.assertEqual(movie.promedio_rating, 0)
                self.assertEqual(movie.total_reviews, 0)

    def test_login_errors_are_visible(self):
        response = self.client.post(reverse('login'), {'username': 'absent', 'password': 'incorrect'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="alert"')
