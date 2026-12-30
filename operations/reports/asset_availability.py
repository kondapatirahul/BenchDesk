"""Review current availability across equipment."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='asset_availability',
    title='Asset availability',
    description='Review current availability across equipment.',
    source='assets',
    roles=(
        'staff',
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
    date_field='',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'available',
            'Available records',
            'count',
            lambda row,ctx: row.get('status') == 'Available',
        ),
        measure(
            'loaned',
            'On loan records',
            'count',
            lambda row,ctx: row.get('status') == 'On loan',
        ),
        measure(
            'repair',
            'Under repair records',
            'count',
            lambda row,ctx: row.get('status') == 'Under repair',
        ),
        measure(
            'ready_rate',
            'Available (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Available',
        ),
    ),
))
