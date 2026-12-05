"""Page views and authenticated review/profile workflows."""
from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import TemplateView
from django.views.generic.edit import FormView

from .forms import ProfileForm, RegistroForm, ReviewForm
from .models import Pelicula, Profile, Review
from .ratings import calcular_estrellas
from .pagination import pagination_context


class HomePageView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        movies = Pelicula.objects.annotate(_rating=Avg('reviews__rating'), _review_count=Count('reviews'))
        context.update(movie_count=movies.count(), featured_movies=movies.order_by('-anio_lanzamiento', 'titulo')[:4])
        return context


class AcercaPageView(TemplateView):
    template_name = "acerca.html"

    def get_context_data(self, **kwargs):
        from .poster_provider import configured
        context = super().get_context_data(**kwargs)
        context['tmdb_enabled'] = configured()
        return context


class PeliculasPageView(TemplateView):
    template_name = "peliculas.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        peliculas = Pelicula.objects.annotate(_rating=Avg('reviews__rating'), _review_count=Count('reviews'))
        query = self.request.GET.get("q", "").strip()[:100]
        genero = self.request.GET.get("genero", "")
        decada = self.request.GET.get("decada", "")
        orden = self.request.GET.get("orden", "")
        if query:
            peliculas = peliculas.filter(Q(titulo__icontains=query) | Q(director__icontains=query))
        if genero:
            peliculas = peliculas.filter(genero=genero)
        if decada:
            try:
                inicio = int(decada)
                if 1850 <= inicio <= 9990:
                    peliculas = peliculas.filter(anio_lanzamiento__range=(inicio, inicio + 9))
            except ValueError:
                pass
        ordering = {
            "fecha_asc": "anio_lanzamiento",
            "fecha_desc": "-anio_lanzamiento",
            "titulo_desc": "-titulo",
        }.get(orden, "titulo")
        page_obj = Paginator(peliculas.order_by(ordering, "pk"), 15).get_page(
            self.request.GET.get("page")
        )
        params = self.request.GET.copy()
        params.pop("page", None)
        context.update(page_obj=page_obj, query=query, generos=Pelicula.GENEROS_CHOICES,
                       pagination_query=params.urlencode(), decades=range((datetime.now().year // 10) * 10, 1840, -10))
        context.update(pagination_context(self.request, page_obj))
        return context


class ReviewsPageView(TemplateView):
    template_name = "reviews.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reviews = Review.objects.select_related("user__profile", "pelicula").order_by(
            "-fecha_creacion", "-pk"
        )
        page_obj = Paginator(reviews, 15).get_page(self.request.GET.get("page"))
        for review in page_obj:
            review.estrellas_completas, review.media_estrella, review.estrellas_vacias = (
                calcular_estrellas(review.rating)
            )
        context.update(reseñas=page_obj, page_obj=page_obj)
        context['community_stats'] = Review.objects.aggregate(
            reviews=Count('pk'), movies=Count('pelicula', distinct=True), people=Count('user', distinct=True)
        )
        context['community_movies'] = Pelicula.objects.filter(reviews__isnull=False).distinct().order_by('-anio_lanzamiento', 'pk')[:12]
        context.update(pagination_context(self.request, page_obj))
        return context


def movie_detail_context(request, pelicula):
    reviews = list(pelicula.reviews.select_related("user__profile").order_by("-fecha_creacion", "-pk"))
    for review in reviews:
        review.estrellas_completas, review.media_estrella, review.estrellas_vacias = (
            calcular_estrellas(review.rating)
        )
    context = {"pelicula": pelicula, "reseñas": reviews}
    if request.user.is_authenticated:
        from .models import LibraryEntry
        from .library_forms import LibraryEntryForm
        entry = LibraryEntry.objects.filter(user=request.user, pelicula=pelicula).first()
        initial = {'status': entry.status, 'favorite': entry.favorite,
                   'watchlists': entry.watchlists.filter(user=request.user)} if entry else {}
        context.update(library_entry=entry, library_form=LibraryEntryForm(user=request.user, initial=initial))
    return context


def pelicula_detail(request, pk):
    pelicula = get_object_or_404(Pelicula, pk=pk)
    if request.method == 'POST':
        return crear_review(request, pk)
    return render(request, 'pelicula_detail.html', movie_detail_context(request, pelicula))


@login_required
def crear_review(request, pk):
    pelicula = get_object_or_404(Pelicula, pk=pk)
    review = Review.objects.filter(pelicula=pelicula, user=request.user).first()
    form = ReviewForm(request.POST if request.method == "POST" else None, instance=review)
    if request.method == "POST" and form.is_valid():
        # The unique database constraint protects concurrent submissions, too.
        Review.objects.update_or_create(
            pelicula=pelicula, user=request.user,
            defaults={"rating": form.cleaned_data["rating"],
                      "comentario": form.cleaned_data["comentario"]},
        )
        return redirect("pelicula_detail", pk=pk)
    return render(request, "crear_review.html", {"form": form, "pelicula": pelicula})


@login_required
def my_profile(request):
    perfil, _ = Profile.objects.select_related('user').get_or_create(user=request.user)
    reviews = Review.objects.filter(user=request.user).select_related('pelicula').order_by('-fecha_creacion', '-pk')
    page_obj = Paginator(reviews, 10).get_page(request.GET.get('page'))
    context = pagination_context(request, page_obj)
    context.update(perfil=perfil, my_reviews=page_obj)
    return render(request, 'my_profile.html', context)


@login_required
def editar_perfil(request):
    perfil, _ = Profile.objects.get_or_create(user=request.user)
    return_to = request.POST.get('return_to', request.GET.get('return_to', ''))
    form = ProfileForm(request.POST if request.method == "POST" else None,
                       request.FILES if request.method == "POST" else None, instance=perfil)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect('library' if return_to == 'library' else 'my_profile')
    return render(request, "editar_perfil.html", {"form": form, 'perfil': perfil, 'return_to': return_to})


class TopPageView(TemplateView):
    template_name = "top.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        year = datetime.now().year
        def ranking(reviews):
            return (reviews.values("pelicula__id", "pelicula__titulo", "pelicula__anio_lanzamiento")
                    .annotate(promedio=Avg("rating"), total=Count("id"))
                    .order_by("-promedio", "-total", "pelicula__titulo", "pelicula__id")[:10])
        movies = Pelicula.objects.annotate(_rating=Avg('reviews__rating'), _review_count=Count('reviews'))
        context.update(favorites=movies.filter(_review_count__gt=0).order_by('-_rating', '-_review_count', 'titulo')[:8],
                       recent=movies.order_by('-anio_lanzamiento', 'titulo')[:4],
                       genres=Pelicula.GENEROS_CHOICES)
        context.update(
            top_del_año=ranking(Review.objects.filter(
                fecha_creacion__year=year, pelicula__anio_lanzamiento=year)),
            top_general=ranking(Review.objects.all()), año_actual=year,
        )
        return context


class SignupView(FormView):
    template_name = "signup.html"
    form_class = RegistroForm
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)


class LoginView(DjangoLoginView):
    template_name = "login.html"
    redirect_authenticated_user = True


