import { HttpInterceptorFn } from '@angular/common/http';
import { randomUUID } from './uuid';

export const contextInterceptor: HttpInterceptorFn = (request, next) => {
  const enriched = request.clone({
    setHeaders: {
      'X-User-ID': 'demo-operator',
      'X-Tenant-ID': 'industrial-demo',
      'X-Roles': 'viewer,model_author,validator,approver,deployer,production_operator',
      'X-Correlation-ID': `ui-${randomUUID()}`
    }
  });
  return next(enriched);
};
