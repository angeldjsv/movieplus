from django import forms
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .editor_views import editorial
from .models import Pelicula, TMDBImportJob
from . import poster_provider, tmdb_import


class ImportForm(forms.Form):
    quantity = forms.IntegerField(label='Películas que quieres añadir', initial=50, min_value=1, max_value=500)
    source = forms.ChoiceField(label='Selección', choices=[('mixed','Populares + bien valoradas'),('top_rated','Bien valoradas'),('popular','Populares')])


@editorial('pages.add_pelicula')
def setup(request):
    form = ImportForm(request.POST if request.method == 'POST' else None)
    error = ''
    if request.method == 'POST' and form.is_valid():
        try:
            job = tmdb_import.prepare(request.user, **form.cleaned_data)
        except (ValueError, poster_provider.PosterError) as failure:
            error = str(failure)
        else:
            return redirect('tmdb_import_job', job_id=job.pk)
    return render(request, 'editor/tmdb_import.html', {
        'form':form, 'error':error, 'total':Pelicula.objects.count(),
        'recent_jobs':TMDBImportJob.objects.filter(owner=request.user).order_by('-created_at')[:5],
    })


@editorial('pages.add_pelicula')
def job_detail(request, job_id):
    job = get_object_or_404(TMDBImportJob, pk=job_id, owner=request.user)
    return render(request, 'editor/tmdb_job.html', {'job':job, 'progress':tmdb_import.progress(job), 'preview':job.candidates[:12]})


@editorial('pages.add_pelicula')
@require_POST
def job_step(request, job_id):
    job = get_object_or_404(TMDBImportJob, pk=job_id, owner=request.user)
    try:
        return JsonResponse(tmdb_import.step(job))
    except Exception:
        return JsonResponse({'paused':True, 'error':'No se pudo guardar. Puedes reanudar la importación sin repetir las películas añadidas.'}, status=503)
