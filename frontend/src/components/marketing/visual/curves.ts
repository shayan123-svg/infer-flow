import { CubicBezierCurve3, Vector3 } from 'three';
import { PROVIDER_Y, ROUTER } from './layout';

export function providerCurve(x: number) {
  return new CubicBezierCurve3(
    new Vector3(0, ROUTER[1], 0),
    new Vector3(0, ROUTER[1] - 1.2, 0),
    new Vector3(x, PROVIDER_Y + 1.4, 0),
    new Vector3(x, PROVIDER_Y + 0.3, 0),
  );
}
