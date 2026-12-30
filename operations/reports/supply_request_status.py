"""Track consumable requests and issue outcomes."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='supply_request_status',
    title='Supply request lifecycle',
    description='Track consumable requests and issue outcomes.',
    source='supply_requests',
    roles=(
        'member',
        'staff',
        'stock',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
        measure(
            'issued_rate',
            'Issued (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Issued',
        ),
    ),
))
