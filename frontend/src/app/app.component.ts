import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="app-header">
      <div>
        <strong>Industrial MLOps</strong>
        <span class="subtitle">Control Plane</span>
      </div>
      <nav aria-label="Primary navigation">
        <a routerLink="/models" routerLinkActive="active">Models</a>
        <a routerLink="/deployments" routerLinkActive="active">Deployments</a>
        <a routerLink="/monitoring" routerLinkActive="active">Monitoring</a>
      </nav>
    </header>
    <main class="page-shell"><router-outlet /></main>
  `
})
export class AppComponent {}
