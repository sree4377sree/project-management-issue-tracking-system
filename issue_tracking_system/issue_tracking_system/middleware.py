from django.conf import settings


class NoCacheMiddleware:
    """
    Prevent browsers from serving stale HTML/CSS/JS during development.

    In production this middleware is effectively a no-op unless DEBUG is True,
    so normal caching (and CDN/whitenoise caching) can work.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.DEBUG:
            return response

        content_type = (response.get('Content-Type') or '').lower()
        is_html = 'text/html' in content_type
        is_static_asset = request.path.startswith(getattr(settings, 'STATIC_URL', '/static/'))
        if is_html or is_static_asset:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
        return response

