import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { ApiService, UiApiError } from '../../core/api.service';
import { ModelDetail, Version, VersionComparison } from '../../core/contracts';
import { StatusChipComponent } from '../../shared/status-chip.component';

@Component({
  selector: 'app-model-detail',
  standalone: true,
  imports: [StatusChipComponent, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (loading()) {
      <section class="panel state-card">Loading model details…</section>
    } @else if (error()) {
      <section class="panel state-card error-state">
        <strong>{{ error()?.message }}</strong><span>Correlation ID: {{ error()?.correlationId }}</span>
      </section>
    } @else if (model()) {
      <section class="page-heading">
        <div><p class="eyebrow">{{ model()?.slug }}</p><h1>{{ model()?.name }}</h1><p>{{ model()?.description }}</p></div>
        <button class="secondary" (click)="openMonitoring()">Open monitoring</button>
      </section>

      <section class="panel">
        <div class="section-heading"><h2>Compare versions</h2><span>Governance and runtime metadata</span></div>
        <div class="toolbar comparison-toolbar">
          <label>Left version
            <select [formControl]="leftVersion">
              @for (version of versions(); track version.id) { <option [value]="version.version">{{ version.version }}</option> }
            </select>
          </label>
          <label>Right version
            <select [formControl]="rightVersion">
              @for (version of versions(); track version.id) { <option [value]="version.version">{{ version.version }}</option> }
            </select>
          </label>
          <button (click)="compare()" [disabled]="!leftVersion.value || !rightVersion.value || leftVersion.value === rightVersion.value">Compare</button>
        </div>
        @if (comparison(); as result) {
          <div class="table-wrap">
            <table>
              <thead><tr><th>Field</th><th>{{ result.left.version }}</th><th>{{ result.right.version }}</th></tr></thead>
              <tbody>
                @for (change of comparisonEntries(); track change.field) {
                  <tr><td><strong>{{ change.field }}</strong></td><td>{{ change.left }}</td><td>{{ change.right }}</td></tr>
                } @empty { <tr><td colspan="3">No material metadata differences.</td></tr> }
              </tbody>
            </table>
          </div>
        }
      </section>
      <section class="panel">
        <div class="section-heading"><h2>Versions</h2><span>{{ versions().length }} registered</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Version</th><th>Runtime</th><th>Validation</th><th>Approval</th><th>Stage</th><th>Actions</th></tr></thead>
            <tbody>
              @for (version of versions(); track version.id) {
                <tr>
                  <td><strong>{{ version.version }}</strong><small>{{ version.framework }} · {{ version.algorithm }}</small></td>
                  <td>{{ version.runtime_type }}</td>
                  <td><app-status-chip [value]="version.validation_status" /></td>
                  <td><app-status-chip [value]="version.approval_status" /></td>
                  <td><app-status-chip [value]="version.lifecycle_stage" /></td>
                  <td class="actions">
                    @if (version.allowed_actions.includes('VALIDATE')) { <button (click)="validate(version)">Validate</button> }
                    @if (version.allowed_actions.includes('APPROVE')) { <button (click)="approve(version)">Approve</button> }
                    @if (version.allowed_actions.includes('DEPLOY_STAGING')) { <button class="secondary" (click)="deploy(version, 'staging')">Deploy to Staging</button> }
                    @if (version.allowed_actions.includes('DEPLOY_PRODUCTION')) { <button class="danger" (click)="deploy(version, 'production')">Deploy to Production</button> }
                    @if (version.allowed_actions.length === 0) { <span class="muted">No lifecycle action available</span> }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }
  `
})
export class ModelDetailComponent {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly modelId = this.route.snapshot.paramMap.get('modelId') ?? '';

  readonly model = signal<ModelDetail | null>(null);
  readonly versions = signal<Version[]>([]);
  readonly loading = signal(true);
  readonly error = signal<UiApiError | null>(null);
  readonly comparison = signal<VersionComparison | null>(null);
  readonly leftVersion = new FormControl('', { nonNullable: true });
  readonly rightVersion = new FormControl('', { nonNullable: true });

  constructor() {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    forkJoin({ model: this.api.getModel(this.modelId), versions: this.api.listVersions(this.modelId) })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ model, versions }) => {
          this.model.set(model);
          this.versions.set(versions);
          if (versions.length > 0) {
            this.leftVersion.setValue(versions.at(-1)?.version ?? versions[0].version);
            this.rightVersion.setValue(versions[0].version);
          }
          this.loading.set(false);
        },
        error: (error: UiApiError) => {
          this.error.set(error);
          this.loading.set(false);
        }
      });
  }

  compare(): void {
    if (!this.leftVersion.value || !this.rightVersion.value || this.leftVersion.value === this.rightVersion.value) {
      return;
    }
    this.api.compareVersions(this.modelId, this.leftVersion.value, this.rightVersion.value)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (comparison) => this.comparison.set(comparison),
        error: (error: UiApiError) => this.error.set(error)
      });
  }

  comparisonEntries(): Array<{ field: string; left: string; right: string }> {
    const changes = (this.comparison()?.changes ?? {}) as Record<
      string,
      { left: unknown; right: unknown }
    >;
    return Object.entries(changes).map(([field, values]) => ({
      field: field.replaceAll('_', ' '),
      left: String(values.left ?? '—'),
      right: String(values.right ?? '—')
    }));
  }

  validate(version: Version): void {
    this.api.validateVersion(this.modelId, version.version).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (updated) => this.replaceVersion(updated),
      error: (error: UiApiError) => this.error.set(error)
    });
  }

  approve(version: Version): void {
    this.api.approveVersion(this.modelId, version.version).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (updated) => this.replaceVersion(updated),
      error: (error: UiApiError) => this.error.set(error)
    });
  }

  deploy(version: Version, environmentName: string): void {
    this.api.requestDeployment(this.modelId, version.version, environmentName)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (deployment) => void this.router.navigate(['/deployments', deployment.id]),
        error: (error: UiApiError) => this.error.set(error)
      });
  }

  openMonitoring(): void {
    void this.router.navigate(['/monitoring'], { queryParams: { model: this.modelId } });
  }

  private replaceVersion(updated: Version): void {
    this.versions.update((items) => items.map((item) => item.id === updated.id ? updated : item));
  }
}
