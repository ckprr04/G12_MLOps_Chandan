import { Routes } from '@angular/router';
import { ModelListComponent } from './features/models/model-list.component';
import { ModelDetailComponent } from './features/models/model-detail.component';
import { DeploymentListComponent } from './features/deployments/deployment-list.component';
import { DeploymentDetailComponent } from './features/deployments/deployment-detail.component';
import { MonitoringComponent } from './features/monitoring/monitoring.component';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'models' },
  { path: 'models', component: ModelListComponent },
  { path: 'models/:modelId', component: ModelDetailComponent },
  { path: 'deployments', component: DeploymentListComponent },
  { path: 'deployments/:deploymentId', component: DeploymentDetailComponent },
  { path: 'monitoring', component: MonitoringComponent },
  { path: '**', redirectTo: 'models' }
];
