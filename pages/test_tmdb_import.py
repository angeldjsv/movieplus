from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Pelicula, Review, TMDBImportJob
from .poster_provider import PosterError
from .test_editor_workspace import sample_poster
from . import tmdb_import


def row(ident=123, **changes):
    return {'id':ident, 'title':f'Nueva historia {ident}', 'original_title':f'New Story {ident}',
            'overview':'Una sinopsis.', 'release_date':'2020-01-01', 'poster_path':'/abc.jpg',
            'adult':False, **changes}


def details(ident=123, **changes):
    return {**row(ident), 'genres':[{'id':18}], 'credits':{'crew':[{'job':'Director','name':'Dirección de prueba'}]}, **changes}


class TMDBBatchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_superuser('importeditor', password='Test-password-324!')
        cls.other = get_user_model().objects.create_superuser('othereditor')
        cls.existing = Pelicula.objects.create(titulo='Existing Film', descripcion='Conservar', anio_lanzamiento=2020)

    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        config=override_settings(MEDIA_ROOT=directory.name)
        config.enable()
        self.addCleanup(config.disable)

    def job(self, **kwargs):
        quantity=kwargs.pop('quantity',1)
        return TMDBImportJob.objects.create(owner=self.owner, target=2, quantity=quantity, candidates=[tmdb_import.candidate(row())], **kwargs)

    def test_prepare_is_preview_only_and_filters_existing_adult_future_and_missing_images(self):
        incoming=[row(1,original_title='Existing Film'), row(2,adult=True), row(3,release_date='2099-01-01'), row(4,poster_path=None)]
        incoming += [row(ident) for ident in range(10,30)]
        with patch('pages.poster_provider.api',return_value={'results':incoming}) as api:
            job=tmdb_import.prepare(self.owner,2,'mixed')
        self.assertEqual(Pelicula.objects.count(),1)
        self.assertEqual(len(job.candidates),12)
        self.assertEqual(job.quantity,2)
        self.assertEqual(job.target,3)
        self.assertNotIn(1,[item['id'] for item in job.candidates])
        self.assertEqual(job.owner,self.owner)
        self.assertEqual(api.call_args.args[0],'discover/movie')

    def test_requesting_sixty_with_250_existing_movies_previews_sixty_additions(self):
        Pelicula.objects.bulk_create([Pelicula(titulo=f'Existing {i}',descripcion='Conservar',anio_lanzamiento=2020) for i in range(249)])
        self.client.force_login(self.owner)
        with patch('pages.poster_provider.api',return_value={'results':[row(i) for i in range(1000,1080)]}):
            response=self.client.post(reverse('tmdb_import'),{'quantity':60,'source':'mixed'})
        self.assertEqual(response.status_code,302)
        job=TMDBImportJob.objects.get()
        self.assertEqual(job.quantity,60)
        self.assertEqual(job.target,310)
        self.assertEqual(job.state,'preview')
        self.assertEqual(Pelicula.objects.count(),250)
        progress=tmdb_import.progress(job)
        self.assertEqual((progress['completed'],progress['goal']),(0,60))
        self.assertFalse(progress['reached'])
        preview=self.client.get(response.url)
        self.assertContains(preview,'Añadiremos 60 películas nuevas')
        self.assertContains(preview,'max="60" value="0"')

    def test_unrelated_catalogue_additions_do_not_consume_batch_quantity(self):
        job=self.job(quantity=2)
        job.target=3
        job.candidates=[tmdb_import.candidate(row(123)),tmdb_import.candidate(row(124))]
        job.save()
        Pelicula.objects.create(titulo='Añadida por otro editor',descripcion='Manual',anio_lanzamiento=2021)
        with patch('pages.poster_provider.api',side_effect=lambda path,params:details(int(path.split('/')[-1]))),patch('pages.poster_provider.download_poster',side_effect=lambda *args:sample_poster()):
            first=tmdb_import.step(job)
            self.assertFalse(first['done'])
            self.assertEqual((first['completed'],first['goal']),(1,2))
            final=tmdb_import.step(job)
        self.assertTrue(final['done'])
        self.assertTrue(final['reached'])
        self.assertEqual(final['added'],2)
        self.assertEqual(Pelicula.objects.count(),4)

    def test_historical_job_keeps_its_total_catalogue_goal(self):
        job=self.job(quantity=None)
        self.assertEqual(tmdb_import.progress(job)['completed'],1)
        with patch('pages.poster_provider.api',return_value=details()),patch('pages.poster_provider.download_poster',side_effect=lambda *args:sample_poster()):
            result=tmdb_import.step(job)
        self.assertTrue(result['done'])
        self.assertTrue(result['reached'])
        self.assertEqual(result['completed'],2)

    def test_imports_full_movie_and_image_without_creating_reviews(self):
        job=self.job()
        with patch('pages.poster_provider.api',return_value=details()) as api, patch('pages.poster_provider.download_poster',side_effect=lambda *args:sample_poster()) as download:
            result=tmdb_import.step(job)
            repeated=tmdb_import.step(job)
        imported=Pelicula.objects.get(tmdb_id=123)
        self.assertEqual(imported.director,'Dirección de prueba')
        self.assertEqual(imported.genero,'drama')
        self.assertEqual(imported.descripcion,'Una sinopsis.')
        self.assertTrue(imported.imagen.storage.exists(imported.imagen.name))
        self.assertEqual(Pelicula.objects.get(pk=self.existing.pk).descripcion,'Conservar')
        self.assertEqual(result['added'],1)
        self.assertTrue(result['reached'])
        self.assertTrue(repeated['done'])
        self.assertFalse(Review.objects.exists())
        api.assert_called_once_with('movie/123',{'language':'es-ES','append_to_response':'credits,alternative_titles'})
        download.assert_called_once_with('/abc.jpg',123)

    def test_legacy_original_title_duplicate_is_skipped_without_network(self):
        item=tmdb_import.candidate(row(original_title='Existing Film'))
        with patch('pages.poster_provider.api') as api:
            self.assertEqual(tmdb_import.import_one(item),'skipped')
        api.assert_not_called()
        self.assertEqual(Pelicula.objects.count(),1)

    def test_network_failure_pauses_without_advancing_and_can_resume(self):
        job=self.job()
        with patch('pages.poster_provider.api',side_effect=PosterError('Autenticación rechazada [HTTP_401]')):
            result=tmdb_import.step(job)
        self.assertTrue(result['paused'])
        self.assertEqual(result['cursor'],0)
        self.assertEqual(Pelicula.objects.count(),1)
        with patch('pages.poster_provider.api',return_value=details()),patch('pages.poster_provider.download_poster',side_effect=lambda *args:sample_poster()):
            self.assertTrue(tmdb_import.step(job)['reached'])

    def test_invalid_image_leaves_no_half_imported_movie(self):
        job=self.job()
        with patch('pages.poster_provider.api',return_value=details()),patch('pages.poster_provider.download_poster',return_value=SimpleUploadedFile('bad.jpg',b'bad bytes')):
            result=tmdb_import.step(job)
        self.assertEqual(Pelicula.objects.count(),1)
        self.assertEqual(result['failed'],1)
        self.assertTrue(result['done'])
        self.assertFalse(result['reached'])

    def test_duplicate_after_preview_does_not_download_or_overwrite(self):
        job=self.job()
        Pelicula.objects.create(tmdb_id=123,titulo='Mantener editada',descripcion='Manual',anio_lanzamiento=2020)
        with patch('pages.poster_provider.api') as api:
            result=tmdb_import.step(job)
        api.assert_not_called()
        self.assertEqual(result['skipped'],1)
        self.assertEqual(result['completed'],0)
        self.assertFalse(result['reached'])
        self.assertEqual(Pelicula.objects.get(tmdb_id=123).descripcion,'Manual')

    def test_in_flight_job_is_not_processed_twice(self):
        job=self.job(lease_until=timezone.now()+timedelta(seconds=80),lease_token='other-request')
        with patch('pages.poster_provider.api') as api:
            self.assertTrue(tmdb_import.step(job)['busy'])
        api.assert_not_called()

    def test_regional_title_duplicate_is_linked_without_overwriting_editorial_data(self):
        item=tmdb_import.candidate(row())
        metadata=details(alternative_titles={'titles':[{'title':'Existing Film','iso_3166_1':'MX'}]})
        with patch('pages.poster_provider.api',return_value=metadata),patch('pages.poster_provider.download_poster') as download:
            self.assertEqual(tmdb_import.import_one(item),'skipped')
        download.assert_not_called()
        self.existing.refresh_from_db()
        self.assertEqual(self.existing.tmdb_id,123)
        self.assertEqual(self.existing.titulo,'Existing Film')
        self.assertEqual(self.existing.descripcion,'Conservar')

    def test_only_owner_with_editor_permissions_can_run_jobs(self):
        job=self.job()
        url=reverse('tmdb_import_step',args=[job.pk])
        self.assertEqual(self.client.post(url).status_code,302)
        self.client.force_login(get_user_model().objects.create_user('reader'))
        self.assertEqual(self.client.post(url).status_code,403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url).status_code,404)
        self.assertEqual(self.client.get(reverse('tmdb_import_job',args=[job.pk])).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).status_code,405)

    def test_preview_page_does_not_start_import(self):
        job=self.job()
        self.client.force_login(self.owner)
        with patch('pages.poster_provider.api') as api:
            response=self.client.get(reverse('tmdb_import_job',args=[job.pk]))
        api.assert_not_called()
        self.assertContains(response,'Comenzar importación')
        self.assertEqual(Pelicula.objects.count(),1)

    def test_quantity_is_validated_before_network_calls(self):
        self.client.force_login(self.owner)
        with patch('pages.poster_provider.api') as api:
            for quantity in (0,-1,501,'invalid'):
                with self.subTest(quantity=quantity):
                    response=self.client.post(reverse('tmdb_import'),{'quantity':quantity,'source':'mixed'})
                    self.assertTrue(response.context['form'].errors)
        api.assert_not_called()
