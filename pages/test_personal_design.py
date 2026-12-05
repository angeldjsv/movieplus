from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from .models import LibraryEntry, Pelicula, Review, Watchlist


class PersonalSpaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('cinepersona')
        cls.other = get_user_model().objects.create_user('otra-persona')
        cls.movie = Pelicula.objects.create(titulo='Mi gran película', descripcion='Una historia', genero='drama')

    def setUp(self):
        self.client.force_login(self.user)

    def test_biography_saves_for_owner_with_preferences_hidden(self):
        response = self.client.post(reverse('editar_perfil'), {
            'bio': 'Historias que me acompañan.', 'favorite_movie': self.movie.pk,
            'favorite_director': 'Sofia Coppola', 'return_to': 'library', 'user': self.other.pk,
        })
        self.assertRedirects(response, reverse('library'))
        profile = self.user.profile
        profile.refresh_from_db()
        self.assertIsNone(profile.favorite_movie)
        self.assertEqual(profile.favorite_director, '')
        self.other.profile.refresh_from_db()
        self.assertEqual(self.other.profile.favorite_director, '')
        response = self.client.get(reverse('library'))
        for text in [self.user.username, 'Historias que me acompañan.', 'personal-avatar']:
            self.assertContains(response, text)
        self.assertNotContains(response, 'library-search')
        self.assertNotContains(response, 'MI PELÍCULA FAVORITA')
        self.assertNotContains(response, 'MI CINEASTA FAVORITO')

    def test_deferred_preferences_are_not_editable_and_external_redirect_is_ignored(self):
        response = self.client.post(reverse('editar_perfil'), {'bio': 'Do not save', 'favorite_movie': 999999})
        self.assertEqual(response.status_code, 302)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.bio, 'Do not save')
        self.assertIsNone(self.user.profile.favorite_movie)
        response = self.client.get(reverse('editar_perfil'))
        self.assertNotContains(response, 'id_favorite_movie')
        self.assertNotContains(response, 'id_favorite_director')
        response = self.client.post(reverse('editar_perfil'), {'bio': 'Updated', 'return_to': 'https://example.invalid/'})
        self.assertRedirects(response, reverse('my_profile'))

    def test_avatar_can_be_reset_without_exposing_storage_paths(self):
        response = self.client.get(reverse('editar_perfil'))
        self.assertContains(response, 'Usar avatar predeterminado')
        self.assertNotContains(response, '>avatars/default.jpg</a>')
        response = self.client.post(reverse('editar_perfil'), {'bio': '', 'avatar-clear': 'on'})
        self.assertRedirects(response, reverse('my_profile'))
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.avatar)

    def test_deleted_favorite_movie_does_not_delete_profile(self):
        profile = self.user.profile
        profile.favorite_movie = self.movie
        profile.save()
        self.movie.delete()
        profile.refresh_from_db()
        self.assertIsNone(profile.favorite_movie)

    def test_collection_tabs_keep_list_and_filters_with_counts_for_that_list(self):
        selected = Watchlist.objects.create(user=self.user, name='Solo mis dramas')
        entry = LibraryEntry.objects.create(user=self.user, pelicula=self.movie, status='watched', favorite=True)
        selected.entries.add(entry)
        other_movie = Pelicula.objects.create(titulo='Fuera de la lista', descripcion='Demo')
        LibraryEntry.objects.create(user=self.user, pelicula=other_movie, status='watchlist')
        url = reverse('watchlist_detail', args=[selected.pk])
        response = self.client.get(url, {'genero': 'drama', 'orden': 'title', 'status': 'watched', 'page': '2'})
        tabs = response.context['library_tabs']
        self.assertEqual([tab['count'] for tab in tabs], [1, 0, 1, 1])
        self.assertTrue(tabs[2]['active'])
        self.assertTrue(all(tab['url'].startswith(url) for tab in tabs))
        self.assertTrue(all('genero=drama' in tab['url'] and 'orden=title' in tab['url'] and 'page=' not in tab['url'] for tab in tabs))

    def test_profile_and_review_text_are_escaped(self):
        profile = self.user.profile
        profile.bio = '<script>alert(1)</script>'
        profile.favorite_director = '<b>Un nombre</b>'
        profile.save()
        response = self.client.get(reverse('library'))
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')
        Review.objects.create(user=self.user, pelicula=self.movie, rating='3.5', comentario='<script>alert(2)</script>')
        self.client.logout()
        response = self.client.get(reverse('reviews'))
        self.assertContains(response, 'review-poster')
        self.assertContains(response, 'width:70%')
        self.assertContains(response, '&lt;script&gt;alert(2)&lt;/script&gt;')
        self.assertNotContains(response, 'Editar mi reseña')

    def test_numbered_pagination_has_no_jump_form(self):
        Pelicula.objects.bulk_create([Pelicula(titulo=f'Film {i}', descripcion='Demo') for i in range(18)])
        response = self.client.get(reverse('peliculas'))
        self.assertContains(response, 'page=2')
        self.assertNotContains(response, 'jump-page')
        self.assertNotContains(response, 'Ir a página')
