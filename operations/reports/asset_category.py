"""Compare equipment categories and availability."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='asset_category',
    title='Equipment category balance',
    description='Compare equipment categories and availability.',
    source='assets',
    roles=(
        'staff',
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Category',
    group=lambda row,ctx: label(row.get('category')),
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
            'unlocated',
            'No room assigned',
            'count',
            lambda row,ctx: not row.get('room'),
        ),
    ),
))
