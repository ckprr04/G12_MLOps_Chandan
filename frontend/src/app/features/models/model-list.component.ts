import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged } from 'rxjs';
import { ApiService, UiApiError } from '../../core/api.service';
import { ModelSummary } from '../../core/contracts';
import { StatusChipComponent } from '../../shared/status-chip.component';

@Component({
  selector: 'app-model-list',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="page-heading">
      <div><p class="eyebrow">Registry</p><h1>Model inventory</h1></div>
      <span class="count">{{ models().length }} shown</span>
    </section>

    <section class="panel toolbar">
      <label for="search">Search models</label>
      <input id="search" type="search" [formControl]="search" placeholder="Name or model ID">
    </section>

    @if (loading()) {
      <section class="panel state-card">Loading model inventory…</section>
    } @else if (error()) {
      <section class="panel state-card error-state">
        <strong>{{ error()?.message }}</strong>
        <span>Correlation ID: {{ error()?.correlationId }}</span>
        <button (click)="load(search.value)">Retry</button>
      </section>
    } @else if (models().length === 0) {
      <section class="panel state-card">No models match the current filter.</section>
    } @else {
      <section class="card-grid">
        @for (model of models(); track model.id) {
          <a class="model-card" [routerLink]="['/models', model.slug]">
            <div class="card-title-row">
              <div><p class="muted">{{ model.slug }}</p><h2>{{ model.name }}</h2></div>
              <app-status-chip [value]="model.monitoring_status" />
            </div>
            <dl class="summary-grid">
              <div><dt>Owner</dt><dd>{{ model.owner }}</dd></div>
              <div><dt>Latest</dt><dd>{{ model.latest_version ?? '—' }}</dd></div>
              <div><dt>Production</dt><dd>{{ model.production_version ?? '—' }}</dd></div>
              <div><dt>Updated</dt><dd>{{ model.updated_at.slice(0, 10) }}</dd></div>
            </dl>
            <div class="tag-row">
              @for (tag of model.tags; track tag) { <span class="tag">{{ tag }}</span> }
            </div>
          </a>
        }
      </section>
    }
  `
})
export class ModelListComponent {
  private readonly api = inject(ApiService);
  private readonly destroyRef = inject(DestroyRef);
  readonly search = new FormControl('', { nonNullable: true });
  readonly models = signal<ModelSummary[]>([]);
  readonly loading = signal(true);
  readonly error = signal<UiApiError | null>(null);

  constructor() {
    this.load();
    this.search.valueChanges
      .pipe(debounceTime(250), distinctUntilChanged(), takeUntilDestroyed(this.destroyRef))
      .subscribe((value) => this.load(value));
  }

  load(search = ''): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.listModels(search).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (response) => {
        this.models.set(response.items);
        this.loading.set(false);
      },
      error: (error: UiApiError) => {
        this.error.set(error);
        this.loading.set(false);
      }
    });
  }
}
