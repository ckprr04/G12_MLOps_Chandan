import { HttpClient, HttpErrorResponse, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, catchError, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import {
  ApiErrorEnvelope,
  Deployment,
  MetricPoint,
  ModelDetail,
  MonitoringSummary,
  PaginatedDeployments,
  PaginatedModels,
  Version,
  VersionComparison
} from './contracts';
import { randomUUID } from './uuid';

export interface UiApiError {
  code: string;
  message: string;
  correlationId: string;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly baseUrl = environment.apiBaseUrl;

  constructor(private readonly http: HttpClient) {}

  listModels(search = ''): Observable<PaginatedModels> {
    const params = search ? new HttpParams().set('search', search) : undefined;
    return this.handle(this.http.get<PaginatedModels>(`${this.baseUrl}/models`, { params }));
  }

  getModel(modelId: string): Observable<ModelDetail> {
    return this.handle(this.http.get<ModelDetail>(`${this.baseUrl}/models/${modelId}`));
  }

  listVersions(modelId: string): Observable<Version[]> {
    return this.handle(this.http.get<Version[]>(`${this.baseUrl}/models/${modelId}/versions`));
  }

  compareVersions(modelId: string, left: string, right: string): Observable<VersionComparison> {
    const params = new HttpParams().set('left', left).set('right', right);
    return this.handle(
      this.http.get<VersionComparison>(
        `${this.baseUrl}/models/${modelId}/versions/compare/result`,
        { params }
      )
    );
  }

  validateVersion(modelId: string, version: string): Observable<Version> {
    return this.handle(
      this.http.post<Version>(`${this.baseUrl}/models/${modelId}/versions/${version}/validate`, {
        passed: true,
        reason: 'Operator confirmed validation evidence.'
      })
    );
  }

  approveVersion(modelId: string, version: string): Observable<Version> {
    return this.handle(
      this.http.post<Version>(`${this.baseUrl}/models/${modelId}/versions/${version}/approvals`, {
        decision: 'APPROVED',
        reason: 'Approved through the operational UI.'
      })
    );
  }

  requestDeployment(modelId: string, version: string, environmentName: string): Observable<Deployment> {
    const headers = new HttpHeaders().set('Idempotency-Key', `ui-deploy-${randomUUID()}`);
    return this.handle(
      this.http.post<Deployment>(
        `${this.baseUrl}/deployments`,
        { model_id: modelId, version, environment: environmentName },
        { headers }
      )
    );
  }

  listDeployments(): Observable<PaginatedDeployments> {
    return this.handle(this.http.get<PaginatedDeployments>(`${this.baseUrl}/deployments`));
  }

  getDeployment(id: string): Observable<Deployment> {
    return this.handle(this.http.get<Deployment>(`${this.baseUrl}/deployments/${id}`));
  }

  retryDeployment(id: string): Observable<Deployment> {
    return this.handle(this.http.post<Deployment>(`${this.baseUrl}/deployments/${id}/retry`, {}));
  }

  rollbackDeployment(id: string): Observable<Deployment> {
    const headers = new HttpHeaders().set('Idempotency-Key', `ui-rollback-${randomUUID()}`);
    return this.handle(
      this.http.post<Deployment>(`${this.baseUrl}/deployments/${id}/rollback`, {}, { headers })
    );
  }

  metrics(modelId: string, environmentName = 'production'): Observable<MetricPoint[]> {
    const params = new HttpParams().set('environment', environmentName);
    return this.handle(
      this.http.get<MetricPoint[]>(`${this.baseUrl}/models/${modelId}/metrics`, { params })
    );
  }

  monitoringSummary(modelId: string, environmentName = 'production'): Observable<MonitoringSummary> {
    const params = new HttpParams().set('environment', environmentName);
    return this.handle(
      this.http.get<MonitoringSummary>(`${this.baseUrl}/models/${modelId}/monitoring-summary`, {
        params
      })
    );
  }

  private handle<T>(request: Observable<T>): Observable<T> {
    return request.pipe(
      catchError((error: HttpErrorResponse) => {
        const envelope = error.error as ApiErrorEnvelope | undefined;
        const uiError: UiApiError = {
          code: envelope?.error?.code ?? 'UNEXPECTED_ERROR',
          message: envelope?.error?.message ?? 'The operation could not be completed.',
          correlationId: envelope?.error?.correlation_id ?? 'not-available'
        };
        return throwError(() => uiError);
      })
    );
  }
}
