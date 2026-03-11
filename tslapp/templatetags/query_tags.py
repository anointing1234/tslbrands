from django import template

register = template.Library()

@register.simple_tag(takes_context=True)
def url_replace(context, field, value):
    """
    Return the current query string with one parameter replaced.
    Usage: ?{% url_replace 'page' 3 %}
    """
    request = context['request']
    params = request.GET.copy()
    params[field] = value
    return params.urlencode()