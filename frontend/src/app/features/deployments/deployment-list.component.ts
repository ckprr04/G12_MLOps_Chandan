import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { ApiService, UiApiError } from '../../core/api.service';
import { Deployment } from '../../core/contracts';
import { StatusChipComponent } from '../../shared/status-chip.component';

@Component({
  selector: 'app-deployment-list',
  standalone: true,
  imports: [RouterLink, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="page-heading"><div><p class="eyebrow">Operations</p><h1>Deployments</h1></div><button (click)="load()">Refresh</button></section>
    @if (loading()) { <section class="panel state-card">Loading deployments…</section> }
    @else if (error()) { <section class="panel state-card error-state"><strong>{{ error()?.message }}</strong><span>{{ error()?.correlationId }}</span></section> }
    @else {
      <section class="panel table-wrap">
        <table>
          <thead><tr><th>Model</th><th>Version</th><th>Environment</th><th>Operation</th><th>Status</th><th>Requested</th></tr></thead>
          <tbody>
            @for (deployment of deployments(); track deployment.id) {
              <tr>
                <td><a [routerLink]="['/deployments', deployment.id]"><strong>{{ deployment.model_slug }}</strong></a></td>
                <td>{{ deployment.version }}</td><td>{{ deployment.environment }}</td><td>{{ deployment.operation }}</td>
                <td><app-status-chip [value]="deployment.status" /></td><td>{{ deployment.created_at.slice(0, 16).replace('T', ' ') }}</td>
              </tr>
            } @empty { <tr><td colspan="6">No deployments are available.</td></tr> }
          </tbody>
        </table>
      </section>
    }
  `
})
export class DeploymentListComponent {
  private readonly api = inject(ApiService);
  private readonly destroyRef = inject(DestroyRef);
  readonly deployments = signal<Deployment[]>([]);
  readonly loading = signal(true);
  readonly error = signal<UiApiError | null>(null);

  constructor() { this.load(); }

  load(): void {
    this.loading.set(true);
    this.api.listDeployments().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (response) => { this.deployments.set(response.items); this.loading.set(false); },
      error: (error: UiApiError) => { this.error.set(error); this.loading.set(false); }
    });
  }
}
