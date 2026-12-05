from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import LibraryEntry, Pelicula, Review, Watchlist


class LibraryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('cinefan', password='Test-password-398!')
        cls.other = get_user_model().objects.create_user('otherfan')
        cls.movie = Pelicula.objects.create(titulo='Una historia', descripcion='Sinopsis', genero='drama', anio_lanzamiento=2024)
        cls.other_movie = Pelicula.objects.create(titulo='Otra historia', descripcion='Sinopsis', genero='accion')
        cls.other_list = Watchlist.objects.create(user=cls.other, name='Lista ajena')

    def setUp(self):
        self.client.force_login(self.user)

    def save_movie(self, **data):
        return self.client.post(reverse('library_save', args=[self.movie.pk]), data)

    def test_anonymous_users_cannot_access_or_mutate_library(self):
        self.client.logout()
        for path in [reverse('library'), reverse('watchlist_create'), reverse('watchlist_detail', args=[self.other_list.pk])]:
            self.assertEqual(self.client.get(path).status_code, 302)
        self.assertEqual(self.save_movie(status='watched').status_code, 302)
        self.assertFalse(LibraryEntry.objects.exists())

    def test_status_favorite_and_multiple_lists_share_one_entry(self):
        lists = [Watchlist.objects.create(user=self.user, name=name) for name in ('Para el finde', 'Con amigos')]
        response = self.save_movie(status='watchlist', favorite='on', watchlists=[item.pk for item in lists])
        self.assertEqual(response.status_code, 302)
        entry = LibraryEntry.objects.get(user=self.user, pelicula=self.movie)
        self.assertEqual(entry.status, 'watchlist')
        self.assertTrue(entry.favorite)
        self.assertEqual(entry.watchlists.count(), 2)
        self.save_movie(status='watched', favorite='on', watchlists=[lists[0].pk])
        entry.refresh_from_db()
        self.assertEqual(LibraryEntry.objects.count(), 1)
        self.assertEqual(entry.status, 'watched')
        self.assertTrue(entry.favorite)
        self.assertEqual(list(entry.watchlists.all()), [lists[0]])

    def test_foreign_list_and_invalid_status_leave_existing_entry_unchanged(self):
        entry = LibraryEntry.objects.create(user=self.user, pelicula=self.movie, status='watchlist')
        for data in [{'status': 'watched', 'watchlists': [self.other_list.pk]}, {'status': 'invalid'}]:
            self.assertEqual(self.save_movie(**data).status_code, 400)
            entry.refresh_from_db()
            self.assertEqual(entry.status, 'watchlist')
            self.assertEqual(entry.watchlists.count(), 0)

    def test_form_cannot_set_another_owner(self):
        self.save_movie(status='watched', user=self.other.pk)
        self.assertEqual(LibraryEntry.objects.get().user, self.user)

    def test_library_and_lists_are_private(self):
        LibraryEntry.objects.create(user=self.other, pelicula=self.other_movie, favorite=True)
        response = self.client.get(reverse('library'))
        self.assertNotContains(response, 'Lista ajena')
        self.assertNotContains(response, self.other_movie.titulo)
        self.assertEqual(response.context['counts']['total'], 0)
        for name in ['watchlist_detail', 'watchlist_edit', 'watchlist_delete']:
            url = reverse(name, args=[self.other_list.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {'name': 'Changed'}).status_code, 404)

    def test_create_edit_and_case_insensitive_duplicate_names(self):
        response = self.client.post(reverse('watchlist_create'), {'name': '  Maratón  ', 'description': 'Domingo'})
        watchlist = Watchlist.objects.get(user=self.user)
        self.assertEqual(watchlist.name, 'Maratón')
        self.assertRedirects(response, reverse('watchlist_detail', args=[watchlist.pk]))
        response = self.client.post(reverse('watchlist_create'), {'name': 'maratón'})
        self.assertContains(response, 'Ya tienes una lista con ese nombre.')
        self.assertEqual(Watchlist.objects.filter(user=self.user).count(), 1)
        self.client.post(reverse('watchlist_edit', args=[watchlist.pk]), {'name': 'Nueva selección'})
        watchlist.refresh_from_db()
        self.assertEqual(watchlist.name, 'Nueva selección')

    def test_deleting_list_keeps_favorites_and_other_list_memberships(self):
        selected = Watchlist.objects.create(user=self.user, name='Temporal')
        remaining = Watchlist.objects.create(user=self.user, name='Conservar')
        plain = LibraryEntry.objects.create(user=self.user, pelicula=self.movie)
        favorite = LibraryEntry.objects.create(user=self.user, pelicula=self.other_movie, favorite=True)
        selected.entries.add(plain, favorite)
        remaining.entries.add(plain)
        url = reverse('watchlist_delete', args=[selected.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Watchlist.objects.filter(pk=selected.pk).exists())
        self.client.post(url)
        self.assertTrue(LibraryEntry.objects.filter(pk=plain.pk).exists())
        self.assertTrue(LibraryEntry.objects.filter(pk=favorite.pk).exists())
        self.client.post(reverse('watchlist_delete', args=[remaining.pk]))
        self.assertFalse(LibraryEntry.objects.filter(pk=plain.pk).exists())
        self.assertTrue(LibraryEntry.objects.filter(pk=favorite.pk).exists())

    def test_clearing_movie_removes_memberships_but_preserves_review(self):
        selected = Watchlist.objects.create(user=self.user, name='Viernes')
        entry = LibraryEntry.objects.create(user=self.user, pelicula=self.movie, status='watched')
        selected.entries.add(entry)
        Review.objects.create(user=self.user, pelicula=self.movie, rating='4.5')
        self.save_movie(status='')
        self.assertFalse(LibraryEntry.objects.filter(pk=entry.pk).exists())
        self.assertEqual(selected.entries.count(), 0)
        self.assertTrue(Review.objects.filter(user=self.user).exists())

    def test_remove_is_post_only_and_owner_scoped(self):
        own = LibraryEntry.objects.create(user=self.user, pelicula=self.movie)
        foreign = LibraryEntry.objects.create(user=self.other, pelicula=self.movie)
        self.assertEqual(self.client.get(reverse('library_remove', args=[own.pk])).status_code, 405)
        self.assertEqual(self.client.post(reverse('library_remove', args=[foreign.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('library_save', args=[self.movie.pk])).status_code, 405)
        self.client.post(reverse('library_remove', args=[own.pk]))
        self.assertTrue(LibraryEntry.objects.filter(pk=foreign.pk).exists())

    def test_filters_counts_pagination_and_missing_poster(self):
        for index in range(27):
            movie = Pelicula.objects.create(titulo=f'Historia {index:02}', descripcion='Demo', genero='drama')
            LibraryEntry.objects.create(user=self.user, pelicula=movie, status='watchlist', favorite=True)
        response = self.client.get(reverse('library'), {'q': 'Historia', 'genero': 'drama', 'status': 'watchlist', 'favorite': '1', 'page': '2'})
        self.assertEqual(len(response.context['entries']), 12)
        self.assertEqual(response.context['counts']['total'], 27)
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, 'page=3')
        self.assertContains(response, 'q=Historia&amp;genero=drama&amp;status=watchlist&amp;favorite=1')
        self.assertContains(response, 'poster-placeholder.svg')
        self.assertNotContains(response, 'jump-page')
        self.assertEqual(self.client.get(reverse('library'), {'page': 'invalid'}).status_code, 200)
        self.assertEqual(self.client.get(reverse('library'), {'page': '999'}).context['page_obj'].number, 3)

    def test_list_filter_and_empty_states(self):
        selected = Watchlist.objects.create(user=self.user, name='Solo una')
        one = LibraryEntry.objects.create(user=self.user, pelicula=self.movie, status='watchlist')
        LibraryEntry.objects.create(user=self.user, pelicula=self.other_movie, status='watched')
        selected.entries.add(one)
        response = self.client.get(reverse('watchlist_detail', args=[selected.pk]))
        self.assertEqual(response.context['page_obj'].paginator.count, 1)
        response = self.client.get(reverse('library'), {'status': 'watched', 'genero': 'drama'})
        self.assertContains(response, 'Ninguna película coincide')

    def test_detail_initializes_saved_choices_without_exposing_other_lists(self):
        self.save_movie(status='watched', favorite='on')
        response = self.client.get(reverse('pelicula_detail', args=[self.movie.pk]))
        self.assertEqual(response.context['library_form'].initial['status'], 'watched')
        self.assertContains(response, 'Guardar en mi biblioteca')
        self.assertNotContains(response, 'Lista ajena')

    def test_unique_entry_and_status_constraints(self):
        LibraryEntry.objects.create(user=self.user, pelicula=self.movie)
        with self.assertRaises(IntegrityError), transaction.atomic():
            LibraryEntry.objects.create(user=self.user, pelicula=self.movie)
        with self.assertRaises(IntegrityError), transaction.atomic():
            LibraryEntry.objects.create(user=self.user, pelicula=self.other_movie, status='other')

    def test_csrf_is_required_for_save(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse('library_save', args=[self.movie.pk]), {'status': 'watched'}).status_code, 403)
