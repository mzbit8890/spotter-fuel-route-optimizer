import django.db.models.deletion
from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='FuelStation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('opis_truckstop_id', models.PositiveIntegerField(db_index=True, unique=True)),
                ('name', models.CharField(max_length=255)),
                ('address', models.CharField(max_length=255)),
                ('city', models.CharField(db_index=True, max_length=120)),
                ('state', models.CharField(db_index=True, max_length=2)),
                ('rack_id', models.PositiveIntegerField(blank=True, null=True)),
                ('retail_price', models.DecimalField(db_index=True, decimal_places=4, max_digits=8)),
                ('latitude', models.FloatField(blank=True, db_index=True, null=True)),
                ('longitude', models.FloatField(blank=True, db_index=True, null=True)),
                ('geocoding_precision', models.CharField(choices=[('exact', 'Exact station/address'), ('city', 'City/state'), ('state', 'State centroid fallback'), ('unknown', 'Unknown')], default='unknown', max_length=20)),
                ('source_file', models.CharField(blank=True, default='', max_length=255)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'ordering': ['retail_price', 'state', 'city']},
        ),
        migrations.CreateModel(
            name='GeocodeCache',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('query', models.CharField(db_index=True, max_length=500, unique=True)),
                ('provider', models.CharField(default='openrouteservice', max_length=50)),
                ('latitude', models.FloatField()),
                ('longitude', models.FloatField()),
                ('confidence', models.FloatField(blank=True, null=True)),
                ('raw_response', models.JSONField(blank=True, default=dict)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name='RouteCache',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('route_key', models.CharField(db_index=True, max_length=128, unique=True)),
                ('start_location', models.CharField(max_length=255)),
                ('finish_location', models.CharField(max_length=255)),
                ('start_latitude', models.FloatField()),
                ('start_longitude', models.FloatField()),
                ('finish_latitude', models.FloatField()),
                ('finish_longitude', models.FloatField()),
                ('total_distance_miles', models.DecimalField(decimal_places=2, max_digits=10)),
                ('route_geojson', models.JSONField()),
                ('provider', models.CharField(default='openrouteservice', max_length=50)),
                ('api_call_count', models.PositiveSmallIntegerField(default=0)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name='RouteRequestLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('start_location', models.CharField(max_length=255)),
                ('finish_location', models.CharField(max_length=255)),
                ('total_distance_miles', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ('estimated_total_fuel_cost', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ('fuel_stop_count', models.PositiveSmallIntegerField(default=0)),
                ('external_api_call_count', models.PositiveSmallIntegerField(default=0)),
                ('response_time_ms', models.PositiveIntegerField(default=0)),
                ('was_route_cached', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={'ordering': ['-created_at']},
        ),
        migrations.AddIndex(
            model_name='fuelstation',
            index=models.Index(fields=['state', 'retail_price'], name='routes_fuel_state_1a909a_idx'),
        ),
        migrations.AddIndex(
            model_name='fuelstation',
            index=models.Index(fields=['latitude', 'longitude'], name='routes_fuel_latitud_ab51a2_idx'),
        ),
        migrations.AddIndex(
            model_name='fuelstation',
            index=models.Index(fields=['state', 'city'], name='routes_fuel_state_7ed75d_idx'),
        ),
        migrations.AddIndex(
            model_name='geocodecache',
            index=models.Index(fields=['provider', 'query'], name='routes_geoc_provide_a656e8_idx'),
        ),
        migrations.AddIndex(
            model_name='routecache',
            index=models.Index(fields=['start_location', 'finish_location'], name='routes_rout_start_l_772e4c_idx'),
        ),
    ]
