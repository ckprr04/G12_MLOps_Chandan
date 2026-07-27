import { ChangeDetectionStrategy, Component, Input } from '@angular/core';

@Component({
  selector: 'app-status-chip',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span class="status-chip" [class]="'status-chip status-' + normalized">{{ value }}</span>`
})
export class StatusChipComponent {
  @Input({ required: true }) value = 'UNKNOWN';

  get normalized(): string {
    return this.value.toLowerCase().replaceAll('_', '-');
  }
}
