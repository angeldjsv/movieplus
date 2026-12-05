def pagination_context(request, page_obj):
    params = request.GET.copy()
    params.pop('page', None)
    return {
        'page_obj': page_obj,
        'page_range': page_obj.paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1),
        'pagination_query': params.urlencode(),
    }
