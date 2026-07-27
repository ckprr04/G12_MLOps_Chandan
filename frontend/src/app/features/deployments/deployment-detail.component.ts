import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { Subject, switchMap, takeWhile, timer } from 'rxjs';
import { ApiService, UiApiError } from '../../core/api.service';
import { Deployment } from '../../core/contracts';
import { StatusChipComponent } from '../../shared/status-chip.component';

@Component({
  selector: 'app-deployment-detail',
  standalone: true,
  imports: [StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (deployment(); as item) {
      <section class="page-heading">
        <div><p class="eyebrow">{{ item.id }}</p><h1>{{ item.model_slug }} · {{ item.version }}</h1><p>{{ item.environment }} · {{ item.operation }}</p></div>
        <app-status-chip [value]="item.status" />
      </section>
      @if (item.failure_message) {
        <section class="panel alert">
          <strong>{{ item.failure_code }}</strong>
          <p>{{ item.failure_message }}</p>
          <small>Failure class: {{ item.failure_class ?? 'UNCLASSIFIED' }} · Retryable: {{ item.retryable ? 'Yes' : 'No' }}</small><br>
          <small>Correlation ID: {{ item.correlation_id }}</small>
        </section>
      }
      <section class="panel actions-panel">
        <div><strong>Allowed operational actions</strong><p>Actions are calculated by the backend policy layer.</p></div>
        <div class="actions">
          @if (item.allowed_actions.includes('RETRY')) { <button (click)="retry()">Retry deployment</button> }
          @if (item.allowed_actions.includes('ROLLBACK')) { <button class="danger" (click)="rollback()">Roll back</button> }
          @if (item.allowed_actions.length === 0) { <span class="muted">{{ noActionReason(item) }}</span> }
        </div>
      </section>
      <section class="two-column">
        <article class="panel">
          <div class="section-heading"><h2>Attempts</h2><span>{{ item.attempts.length }}</span></div>
          @for (attempt of item.attempts; track attempt.id) {
            <div class="attempt-row"><div><strong>Attempt {{ attempt.attempt_number }}</strong><p>{{ attempt.error_message ?? 'No recorded error' }}</p></div><app-status-chip [value]="attempt.status" /></div>
          }
        </article>
        <article class="panel">
          <div class="section-heading"><h2>Event timeline</h2><span>{{ item.events.length }}</span></div>
          <ol class="timeline">
            @for (event of item.events; track event.id) {
              <li><span></span><div><strong>{{ event.event_type }}</strong><p>{{ event.previous_status ?? '—' }} → {{ event.new_status ?? '—' }}</p><small>{{ event.created_at.replace('T', ' ').slice(0, 19) }} · {{ event.actor_id }}</small></div></li>
            }
          </ol>
        </article>
      </section>
    } @else if (error()) {
      <section class="panel state-card error-state"><strong>{{ error()?.message }}</strong><span>Correlation ID: {{ error()?.correlationId }}</span></section>
    } @else { <section class="panel state-card">Loading deployment and polling its state…</section> }
  `
})
export class DeploymentDetailComponent {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly deploymentId = this.route.snapshot.paramMap.get('deploymentId') ?? '';
  private readonly refresh$ = new Subject<void>();
  private readonly terminal = new Set(['SUCCEEDED', 'FAILED', 'ROLLED_BACK']);

  readonly deployment = signal<Deployment | null>(null);
  readonly error = signal<UiApiError | null>(null);

  constructor() {
    this.refresh$
      .pipe(
        switchMap(() => timer(0, 2000).pipe(
          switchMap(() => this.api.getDeployment(this.deploymentId)),
          takeWhile((deployment) => !this.terminal.has(deployment.status), true)
        )),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe({
        next: (deployment) => this.deployment.set(deployment),
        error: (error: UiApiError) => this.error.set(error)
      });
    this.refresh$.next();
  }

  retry(): void {
    this.api.retryDeployment(this.deploymentId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (deployment) => { this.deployment.set(deployment); this.refresh$.next(); },
      error: (error: UiApiError) => this.error.set(error)
    });
  }

  rollback(): void {
    const confirmed = window.confirm(
      'Roll back Production to the previous known-good version? This creates a new audited deployment.'
    );
    if (!confirmed) {
      return;
    }
    this.api.rollbackDeployment(this.deploymentId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (deployment) => { this.deployment.set(deployment); this.refresh$.next(); },
      error: (error: UiApiError) => this.error.set(error)
    });
  }

  noActionReason(item: Deployment): string {
    if (item.status === 'SUCCEEDED' && item.environment === 'production') {
      return 'Rollback unavailable: no previous known-good active Production deployment is eligible.';
    }
    if (item.status === 'FAILED' && !item.retryable) {
      return 'Retry unavailable: resolve the policy or artifact condition before requesting a new deployment.';
    }
    return 'No action is currently allowed by the backend policy.';
  }
}
