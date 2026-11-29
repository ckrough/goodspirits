{#- Changelog entry body. The title line comes from title_format in towncrier.toml. -#}
{%- for category, val in definitions.items() if category in sections[""] %}

### {{ val["name"] }}

{% for text, issues in sections[""][category].items() -%}
{% if category == "eval" -%}
{{ text | replace("\n  ", "\n") }}
{% else -%}
- {{ text }}{% if issues %} ({{ issues | join(", ") }}){% endif %}

{% endif -%}
{%- endfor %}
{%- endfor %}

