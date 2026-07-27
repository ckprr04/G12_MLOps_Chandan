import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { DeploymentDetailComponent } from './deployment-detail.component';

describe('DeploymentDetailComponent', () => {
  let fixture: ComponentFixture<DeploymentDetailComponent>;
  const api = jasmine.createSpyObj<ApiService>('ApiService', ['getDeployment', 'retryDeployment', 'rollbackDeployment']);

  beforeEach(async () => {
    api.getDeployment.and.returnValue(of({
      id: 'dep-1', model_slug: 'pump', version: '1.0.0', environment: 'staging', operation: 'DEPLOY',
      status: 'SUCCEEDED', failure_class: null, failure_code: null, failure_message: null,
      retryable: false, correlation_id: 'corr-1', created_at: '2026-07-26T00:00:00Z', completed_at: null,
      attempts: [], events: [], allowed_actions: []
    }));
    await TestBed.configureTestingModule({
      imports: [DeploymentDetailComponent],
      providers: [
        provideHttpClient(),
        { provide: ApiService, useValue: api },
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: { get: () => 'dep-1' } } } }
      ]
    }).compileComponents();
    fixture = TestBed.createComponent(DeploymentDetailComponent);
    fixture.detectChanges();
  });

  it('stops with a terminal deployment state', () => {
    expect(fixture.nativeElement.textContent).toContain('SUCCEEDED');
    expect(api.getDeployment).toHaveBeenCalled();
  });
});
