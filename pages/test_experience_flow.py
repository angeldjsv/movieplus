import re
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from .models import Watchlist, Pelicula, LibraryEntry
from .forms import ProfileForm

class ExperienceFlowTests(TestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_user('owner',email='owner@example.com',password='Original-pass-923!')
        self.other=get_user_model().objects.create_user('other',password='Other-pass-923!')

    def test_private_list_returns_branded_404_without_disclosing_owner(self):
        watchlist=Watchlist.objects.create(user=self.owner,name='Secret marathon')
        self.client.force_login(self.other)
        response=self.client.get(reverse('watchlist_detail',args=[watchlist.pk]))
        self.assertEqual(response.status_code,404)
        self.assertContains(response,'Esta página no está disponible.',status_code=404)
        self.assertNotContains(response,'Secret marathon',status_code=404)
        self.assertNotContains(response,'No Watchlist',status_code=404)

    def test_inline_creation_keeps_existing_status_and_favorite(self):
        movie=Pelicula.objects.create(titulo='Historia',descripcion='Sinopsis',anio_lanzamiento=2020)
        entry=LibraryEntry.objects.create(user=self.owner,pelicula=movie,status='watched',favorite=True)
        self.client.force_login(self.owner)
        response=self.client.post(reverse('watchlist_create'),{'name':'Mi nueva lista','movie':movie.pk})
        self.assertRedirects(response,reverse('pelicula_detail',args=[movie.pk])+'#library-controls')
        entry.refresh_from_db()
        self.assertEqual(entry.status,'watched')
        self.assertTrue(entry.favorite)
        self.assertTrue(entry.watchlists.filter(user=self.owner,name='Mi nueva lista').exists())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_roundtrip_and_single_use_link(self):
        response=self.client.post(reverse('password_reset'),{'email':'owner@example.com'})
        self.assertRedirects(response,reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox),1)
        url=re.search(r'http://testserver([^\s]+)',mail.outbox[0].body).group(1)
        response=self.client.get(url)
        confirm=response.url
        response=self.client.post(confirm,{'new_password1':'Changed-pass-246!','new_password2':'Changed-pass-246!'})
        self.assertRedirects(response,reverse('password_reset_complete'))
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password('Changed-pass-246!'))
        self.assertContains(self.client.get(url),'Este enlace ya no es válido')
        self.client.post(reverse('password_reset'),{'email':'missing@example.com'})
        self.assertEqual(len(mail.outbox),1)

    def test_existing_user_can_add_recovery_email_in_profile(self):
        profile=self.other.profile
        form=ProfileForm({'bio':'Cine','email':'other@example.com'},instance=profile)
        self.assertTrue(form.is_valid(),form.errors)
        form.save()
        self.other.refresh_from_db()
        self.assertEqual(self.other.email,'other@example.com')
