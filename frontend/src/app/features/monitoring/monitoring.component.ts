import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { forkJoin } from 'rxjs';
import { ApiService, UiApiError } from '../../core/api.service';
import { MetricPoint, MonitoringSummary } from '../../core/contracts';
import { StatusChipComponent } from '../../shared/status-chip.component';

@Component({
  selector: 'app-monitoring',
  standalone: true,
  imports: [ReactiveFormsModule, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="page-heading"><div><p class="eyebrow">Telemetry</p><h1>Monitoring dashboard</h1><p>Synthetic assignment telemetry; future-dated records are excluded until their timestamp is reached.</p></div></section>
    <section class="panel toolbar monitoring-filter">
      <label>Model ID<input [formControl]="modelId" placeholder="pump-failure-predictor"></label>
      <label>Environment<select [formControl]="environmentName"><option value="production">Production</option><option value="staging">Staging</option></select></label>
      <button (click)="load()">Load metrics</button>
    </section>
    @if (error()) { <section class="panel state-card error-state"><strong>{{ error()?.message }}</strong><span>{{ error()?.correlationId }}</span></section> }
    @if (summary(); as current) {
      <section class="panel monitoring-status">
        <div><p class="eyebrow">Overall health</p><app-status-chip [value]="current.status" /></div>
        <ul>@for (reason of current.reasons; track reason) { <li>{{ reason }}</li> } @empty { <li>All configured operating thresholds are healthy.</li> }</ul>
      </section>
      @if (current.latest; as latest) {
        <section class="metric-grid">
          <article class="metric"><span>Latency</span><strong>{{ latest.latency_ms.toFixed(1) }} ms</strong></article>
          <article class="metric"><span>Throughput</span><strong>{{ formatThroughput(latest.throughput_rpm) }} requests/min</strong></article>
          <article class="metric"><span>Error rate</span><strong>{{ (latest.error_rate * 100).toFixed(2) }}%</strong></article>
          <article class="metric"><span>Quality</span><strong>{{ (latest.quality_score * 100).toFixed(1) }}%</strong></article>
          <article class="metric"><span>Drift</span><strong>{{ latest.drift_score.toFixed(3) }}</strong></article>
          <article class="metric"><span>Availability</span><strong>{{ latest.availability.toFixed(3) }}%</strong></article>
          <article class="metric"><span>Last successful inference (derived)</span><strong class="metric-date">{{ formatTelemetryTime(latest.last_successful_inference_at) }}</strong></article>
        </section>
      }
      <section class="panel table-wrap">
        <div class="section-heading"><h2>Metric history</h2><span>{{ metrics().length }} points</span></div>
        <table><thead><tr><th>Date</th><th>Version</th><th>Latency</th><th>Error</th><th>Quality</th><th>Drift</th><th>Availability</th></tr></thead>
          <tbody>@for (metric of metrics(); track metric.timestamp) {<tr><td>{{ metric.timestamp.slice(0,10) }}</td><td>{{ metric.version }}</td><td>{{ metric.latency_ms.toFixed(1) }}</td><td>{{ (metric.error_rate*100).toFixed(2) }}%</td><td>{{ (metric.quality_score*100).toFixed(1) }}%</td><td>{{ metric.drift_score.toFixed(3) }}</td><td>{{ metric.availability.toFixed(3) }}%</td></tr>}</tbody>
        </table>
      </section>
    }
  `
})
export class MonitoringComponent {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  readonly modelId = new FormControl(this.route.snapshot.queryParamMap.get('model') ?? 'pump-failure-predictor', { nonNullable: true });
  readonly environmentName = new FormControl('production', { nonNullable: true });
  readonly summary = signal<MonitoringSummary | null>(null);
  readonly metrics = signal<MetricPoint[]>([]);
  readonly error = signal<UiApiError | null>(null);

  constructor() { this.load(); }

  formatTelemetryTime(value: string | null): string {
    return value ? value.slice(0, 16).replace('T', ' ') : 'Unknown';
  }

  formatThroughput(value: number): string {
    return value.toLocaleString('en-US', { maximumFractionDigits: 0 });
  }

  load(): void {
    this.error.set(null);
    forkJoin({
      summary: this.api.monitoringSummary(this.modelId.value, this.environmentName.value),
      metrics: this.api.metrics(this.modelId.value, this.environmentName.value)
    }).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: ({ summary, metrics }) => { this.summary.set(summary); this.metrics.set(metrics); },
      error: (error: UiApiError) => this.error.set(error)
    });
  }
}
