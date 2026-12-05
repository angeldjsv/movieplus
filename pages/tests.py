from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .forms import ReviewForm
from .models import Pelicula, Review
from .ratings import calcular_estrellas


class MoviePlusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("reviewer", password="Test-password-498!")
        cls.other = get_user_model().objects.create_user("other", password="Test-password-498!")
        cls.movie = Pelicula.objects.create(
            titulo="The Last Signal", descripcion="A fictional demo movie.",
            director="Demo Director", genero="ciencia_ficcion", anio_lanzamiento=2024,
        )

    def login(self):
        self.client.force_login(self.user)

    def test_public_pages_and_movie_without_poster(self):
        for name in ["home", "peliculas", "reviews", "top", "acerca", "login", "signup"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        response = self.client.get(reverse("pelicula_detail", args=[self.movie.pk]))
        self.assertContains(response, "poster-placeholder.svg")
        self.assertContains(response, "2024")
        self.assertContains(response, "Ciencia Ficción")

    def test_profile_renders_with_missing_avatar(self):
        self.login()
        self.user.profile.avatar = "avatars/missing.jpg"
        self.user.profile.save()
        self.assertContains(self.client.get(reverse("my_profile")), "default-avatar.jpg")

    def test_profile_edit(self):
        self.login()
        response = self.client.post(reverse("editar_perfil"), {"bio": "Movie fan"})
        self.assertRedirects(response, reverse("my_profile"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.bio, "Movie fan")

    def test_profile_and_review_require_login(self):
        for path in [reverse("my_profile"), reverse("editar_perfil"),
                     reverse("crear_review", args=[self.movie.pk])]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 302)

    def test_anonymous_post_does_not_create_review(self):
        response = self.client.post(reverse("pelicula_detail", args=[self.movie.pk]),
                                    {"rating": "4.0", "comentario": "Unauthorized"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Review.objects.exists())

    def test_review_create_and_edit_share_one_record(self):
        self.login()
        for name, rating in [("crear_review", "4.0"), ("pelicula_detail", "4.5")]:
            response = self.client.post(reverse(name, args=[self.movie.pk]),
                                        {"rating": rating, "comentario": "My opinion"})
            self.assertRedirects(response, reverse("pelicula_detail", args=[self.movie.pk]))
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Review.objects.get().rating, Decimal("4.5"))
        edit = self.client.get(reverse("crear_review", args=[self.movie.pk]))
        self.assertEqual(edit.context["form"].instance.pk, Review.objects.get().pk)

    def test_review_edit_cannot_change_another_author(self):
        existing = Review.objects.create(user=self.other, pelicula=self.movie, rating="2.0")
        self.login()
        self.client.post(reverse("crear_review", args=[self.movie.pk]),
                         {"rating": "5.0", "comentario": "Different author"})
        existing.refresh_from_db()
        self.assertEqual(existing.rating, Decimal("2.0"))
        self.assertEqual(Review.objects.count(), 2)

    def test_invalid_ratings_do_not_save(self):
        self.login()
        for rating in ["0", "5.5", "4.2", "oops"]:
            with self.subTest(rating=rating):
                response = self.client.post(reverse("crear_review", args=[self.movie.pk]),
                                            {"rating": rating, "comentario": "Invalid"})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
        self.assertFalse(Review.objects.exists())

    def test_unique_review_constraint(self):
        Review.objects.create(user=self.user, pelicula=self.movie, rating="3.5")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(user=self.user, pelicula=self.movie, rating="4.0")

    def test_database_rating_range(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(user=self.user, pelicula=self.movie, rating="0.0")

    def test_catalog_search_filters_and_bad_parameters(self):
        response = self.client.get(reverse("peliculas"), {"q": "signal", "genero": "ciencia_ficcion"})
        self.assertContains(response, self.movie.titulo)
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertContains(self.client.get(reverse("peliculas"), {"q": "absent"}), "No se encontraron")
        self.assertEqual(self.client.get(reverse("peliculas"),
                         {"decada": "999999999999999999999", "page": "invalid"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("peliculas"), {"decada": "invalid"}).status_code, 200)

    def test_pagination_keeps_search_and_ordering(self):
        Pelicula.objects.bulk_create([
            Pelicula(titulo=f"Signal {i:02}", descripcion="Demo", genero="ciencia_ficcion")
            for i in range(20)
        ])
        response = self.client.get(reverse("peliculas"),
                                   {"q": "Signal", "orden": "fecha_desc", "page": 1})
        self.assertContains(response, "q=Signal&amp;orden=fecha_desc")
        self.assertEqual(len(response.context["page_obj"]), 15)

    def test_ratings_and_top_ranking(self):
        Review.objects.create(user=self.user, pelicula=self.movie, rating="4.5")
        Review.objects.create(user=self.other, pelicula=self.movie, rating="5.0")
        self.assertEqual(self.movie.promedio_rating, Decimal('4.8'))
        self.assertEqual(calcular_estrellas(4.8), (5, 0, 0))
        self.assertEqual(calcular_estrellas(3.5), (3, 1, 1))
        self.assertEqual(calcular_estrellas(0), (0, 0, 5))
        response = self.client.get(reverse("top"))
        self.assertEqual(response.context["top_general"][0]["total"], 2)
        self.assertContains(self.client.get(reverse("reviews")), self.movie.titulo)

    def test_signup_creates_profile_and_duplicate_username_is_rejected(self):
        data = {"username": "newfan", "password1": "Secure-test-password-197!",
                "password2": "Secure-test-password-197!"}
        data["email"] = "signup@example.com"
        self.assertRedirects(self.client.post(reverse("signup"), data), reverse("login"))
        self.assertTrue(get_user_model().objects.get(username="newfan").profile)
        response = self.client.post(reverse("signup"), data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)

    def test_missing_movie_is_404(self):
        self.assertEqual(self.client.get(reverse("pelicula_detail", args=[9999])).status_code, 404)

    def test_logout_requires_post(self):
        self.login()
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))

    def test_demo_seed_is_repeatable_without_creating_accounts(self):
        before = get_user_model().objects.count()
        out = StringIO()
        call_command("seed_demo", stdout=out)
        count = Pelicula.objects.count()
        call_command("seed_demo", stdout=out)
        self.assertEqual(Pelicula.objects.count(), count)
        self.assertEqual(get_user_model().objects.count(), before)
