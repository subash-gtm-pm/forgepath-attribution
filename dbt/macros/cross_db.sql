{% macro days_between(start_expr, end_expr) %}
    {{ return(adapter.dispatch('days_between', 'forgepath')(start_expr, end_expr)) }}
{% endmacro %}

{% macro duckdb__days_between(start_expr, end_expr) %}
    date_diff('day', cast({{ start_expr }} as date), cast({{ end_expr }} as date))
{% endmacro %}

{% macro snowflake__days_between(start_expr, end_expr) %}
    datediff('day', cast({{ start_expr }} as date), cast({{ end_expr }} as date))
{% endmacro %}

{% macro bigquery__days_between(start_expr, end_expr) %}
    date_diff(cast({{ end_expr }} as date), cast({{ start_expr }} as date), day)
{% endmacro %}

{% macro default__days_between(start_expr, end_expr) %}
    date_diff('day', cast({{ start_expr }} as date), cast({{ end_expr }} as date))
{% endmacro %}

{% macro add_days(ts_expr, days_expr) %}
    {{ return(adapter.dispatch('add_days', 'forgepath')(ts_expr, days_expr)) }}
{% endmacro %}

{% macro duckdb__add_days(ts_expr, days_expr) %}
    ({{ ts_expr }} + ({{ days_expr }}) * interval '1 day')
{% endmacro %}

{% macro snowflake__add_days(ts_expr, days_expr) %}
    dateadd('day', {{ days_expr }}, {{ ts_expr }})
{% endmacro %}

{% macro bigquery__add_days(ts_expr, days_expr) %}
    timestamp_micros(
        unix_micros({{ ts_expr }}) + cast({{ days_expr }} as int64) * 86400000000
    )
{% endmacro %}

{% macro default__add_days(ts_expr, days_expr) %}
    ({{ ts_expr }} + ({{ days_expr }}) * interval '1 day')
{% endmacro %}

{% macro power2(exponent_expr) %}
    {{ return(adapter.dispatch('power2', 'forgepath')(exponent_expr)) }}
{% endmacro %}

{% macro duckdb__power2(exponent_expr) %}
    power(2, {{ exponent_expr }})
{% endmacro %}

{% macro snowflake__power2(exponent_expr) %}
    power(2, {{ exponent_expr }})
{% endmacro %}

{% macro bigquery__power2(exponent_expr) %}
    pow(2, {{ exponent_expr }})
{% endmacro %}

{% macro default__power2(exponent_expr) %}
    power(2, {{ exponent_expr }})
{% endmacro %}

{% macro path_agg(column_expr, order_expr) %}
    {{ return(adapter.dispatch('path_agg', 'forgepath')(column_expr, order_expr)) }}
{% endmacro %}

{% macro duckdb__path_agg(column_expr, order_expr) %}
    string_agg({{ column_expr }}, ' > ' order by {{ order_expr }})
{% endmacro %}

{% macro snowflake__path_agg(column_expr, order_expr) %}
    listagg({{ column_expr }}, ' > ') within group (order by {{ order_expr }})
{% endmacro %}

{% macro bigquery__path_agg(column_expr, order_expr) %}
    string_agg({{ column_expr }}, ' > ' order by {{ order_expr }})
{% endmacro %}

{% macro default__path_agg(column_expr, order_expr) %}
    string_agg({{ column_expr }}, ' > ' order by {{ order_expr }})
{% endmacro %}

{% macro email_domain(email_expr) %}
    {{ return(adapter.dispatch('email_domain', 'forgepath')(email_expr)) }}
{% endmacro %}

{% macro duckdb__email_domain(email_expr) %}
    lower(split_part({{ email_expr }}, '@', 2))
{% endmacro %}

{% macro snowflake__email_domain(email_expr) %}
    lower(split_part({{ email_expr }}, '@', 2))
{% endmacro %}

{% macro bigquery__email_domain(email_expr) %}
    lower(split({{ email_expr }}, '@')[safe_offset(1)])
{% endmacro %}

{% macro default__email_domain(email_expr) %}
    lower(split_part({{ email_expr }}, '@', 2))
{% endmacro %}

{% macro month_bucket(ts_expr) %}
    {{ return(adapter.dispatch('month_bucket', 'forgepath')(ts_expr)) }}
{% endmacro %}

{% macro duckdb__month_bucket(ts_expr) %}
    date_trunc('month', {{ ts_expr }})
{% endmacro %}

{% macro snowflake__month_bucket(ts_expr) %}
    date_trunc('month', {{ ts_expr }})
{% endmacro %}

{% macro bigquery__month_bucket(ts_expr) %}
    timestamp_trunc({{ ts_expr }}, month)
{% endmacro %}

{% macro default__month_bucket(ts_expr) %}
    date_trunc('month', {{ ts_expr }})
{% endmacro %}
