import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { ModelListComponent } from './model-list.component';

describe('ModelListComponent', () => {
  let fixture: ComponentFixture<ModelListComponent>;
  const api = jasmine.createSpyObj<ApiService>('ApiService', ['listModels']);

  beforeEach(async () => {
    api.listModels.and.returnValue(of({ items: [], page: 1, page_size: 25, total: 0 }));
    await TestBed.configureTestingModule({
      imports: [ModelListComponent],
      providers: [provideHttpClient(), provideRouter([]), { provide: ApiService, useValue: api }]
    }).compileComponents();
    fixture = TestBed.createComponent(ModelListComponent);
    fixture.detectChanges();
  });

  it('renders the empty state', () => {
    expect(fixture.nativeElement.textContent).toContain('No models match');
  });
});
