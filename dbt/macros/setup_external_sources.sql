{% macro setup_external_sources() %}
    {{ return(adapter.dispatch('setup_external_sources', 'forgepath')()) }}
{% endmacro %}

{% macro duckdb__setup_external_sources() %}
    {% set raw_dir = env_var('RAW_DIR', '../data/raw') %}
    {% set credits = env_var('CREDITS_PATH', '../data/derived/channel_credits.parquet') %}
    create schema if not exists raw;
    create schema if not exists derived;
    {% for name in [
        'accounts',
        'contacts',
        'opportunities',
        'opportunity_contact_roles',
        'ad_clicks',
        'ad_spend_daily',
        'web_sessions',
        'webinar_attendance',
        'email_events',
        'sdr_meetings',
        'identity_links',
        'cost_centers_monthly'
    ] %}
    create or replace view raw.{{ name }} as
        select * from read_parquet('{{ raw_dir }}/{{ name }}.parquet');
    {% endfor %}
    create or replace view derived.channel_credits as
        select * from read_parquet('{{ credits }}');
{% endmacro %}

{% macro snowflake__setup_external_sources() %}
    select 1 as snowflake_sources_loaded_outside_dbt
{% endmacro %}

{% macro bigquery__setup_external_sources() %}
    select 1 as bigquery_sources_loaded_outside_dbt
{% endmacro %}

{% macro default__setup_external_sources() %}
    select 1 as sources_loaded_outside_dbt
{% endmacro %}
