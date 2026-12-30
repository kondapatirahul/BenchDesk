"""Compare request cohorts."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_request_month',
    title='Supply request intake month',
    description='Compare request cohorts.',
    source='supply_requests',
    roles=(
        'member',
        'staff',
        'stock',
        'audit',
        'admin',
    ),
    dimension='Creation month',
    group=lambda row,ctx: month(row.get('created')),
    date_field='created',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'requested',
            'Requested records',
            'count',
            lambda row,ctx: row.get('status') == 'Requested',
        ),
        measure(
            'issued',
            'Issued records',
            'count',
            lambda row,ctx: row.get('status') == 'Issued',
        ),
        measure(
            'cancelled',
            'Cancelled records',
            'count',
            lambda row,ctx: row.get('status') == 'Cancelled',
        ),
    ),
))
