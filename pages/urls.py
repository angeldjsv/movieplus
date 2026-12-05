from django.urls import path
from . import views, editor_views, library_views, tmdb_import_views
from .views import (
                    HomePageView,
                    AcercaPageView,
                    PeliculasPageView, 
                    ReviewsPageView, 
                    TopPageView,
                    LoginView, 
                    pelicula_detail,
                    editar_perfil,
                    my_profile,
)
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth.views import LogoutView
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('recuperar-contrasena/', auth_views.PasswordResetView.as_view(template_name='registration/password_reset_form.html', email_template_name='registration/password_reset_email.txt', subject_template_name='registration/password_reset_subject.txt'), name='password_reset'),
    path('recuperar-contrasena/enviado/', auth_views.PasswordResetDoneView.as_view(template_name='registration/password_reset_done.html'), name='password_reset_done'),
    path('restablecer/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='registration/password_reset_confirm.html'), name='password_reset_confirm'),
    path('restablecer/listo/', auth_views.PasswordResetCompleteView.as_view(template_name='registration/password_reset_complete.html'), name='password_reset_complete'),
    path('mi-biblioteca/', library_views.library, name='library'),
    path('mi-biblioteca/listas/nueva/', library_views.edit_list, name='watchlist_create'),
    path('mi-biblioteca/listas/<int:list_id>/', library_views.library, name='watchlist_detail'),
    path('mi-biblioteca/listas/<int:list_id>/editar/', library_views.edit_list, name='watchlist_edit'),
    path('mi-biblioteca/listas/<int:list_id>/eliminar/', library_views.delete_list, name='watchlist_delete'),
    path('mi-biblioteca/peliculas/<int:pk>/guardar/', library_views.save_movie, name='library_save'),
    path('mi-biblioteca/entradas/<int:pk>/retirar/', library_views.remove_movie, name='library_remove'),
    path('gestion/', editor_views.dashboard, name='editor_dashboard'),
    path('gestion/nueva/', editor_views.add_movie, name='editor_add'),
    path('gestion/importar/', editor_views.import_movies, name='editor_import'),
    path('gestion/tmdb/', tmdb_import_views.setup, name='tmdb_import'),
    path('gestion/tmdb/<uuid:job_id>/', tmdb_import_views.job_detail, name='tmdb_import_job'),
    path('gestion/tmdb/<uuid:job_id>/paso/', tmdb_import_views.job_step, name='tmdb_import_step'),
    path('gestion/<int:pk>/editar/', editor_views.edit_movie, name='editor_edit'),
    path('gestion/<int:pk>/portada/', editor_views.posters, name='editor_posters'),
    path('', HomePageView.as_view(), name='home'),
    path('acerca/', AcercaPageView.as_view(), name='acerca'),
    path('peliculas/', PeliculasPageView.as_view(), name='peliculas'),
    path('reviews/', ReviewsPageView.as_view(), name='reviews'),
    path('descubrir/', TopPageView.as_view(), name='descubrir'),
    path('top/', TopPageView.as_view(), name='top'),
    path('signup/', views.SignupView.as_view(), name='signup'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('peliculas/<int:pk>/', pelicula_detail, name='pelicula_detail'),
    path('peliculas/<int:pk>/review/', views.crear_review, name='crear_review'),
    path('my_profile/', my_profile, name='my_profile'),
    path('editar_perfil/', editar_perfil, name='editar_perfil'),
]
