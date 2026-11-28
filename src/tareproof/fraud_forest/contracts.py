from dataclasses import dataclass
from typing import Callable
import numpy as np

@dataclass(frozen=True, slots=True)
class tare_Fitted:
    name: str
    predictor: Callable
    parameters: dict
    input_width: int
    classification: bool
    training_count: int

    def batch(self, matrix):
        values = np.asarray(matrix,dtype=float)
        if values.ndim != 2 or values.shape[1] != self.input_width:
            raise ValueError('预测特征列数不匹配')
        if not np.isfinite(values).all():
            raise ValueError('预测含非有限特征')
        if not len(values):
            return np.empty(0,dtype=float)
        tare_estimates = np.asarray(self.predictor(values),dtype=float)
        if tare_estimates.shape != (len(values),) or not np.isfinite(tare_estimates).all():
            raise ValueError('预测时出现非有限值或维度错误')
        return np.clip(tare_estimates,0.,1. if self.classification else np.inf)

    def predict(self, values):
        return float(self.batch(np.asarray(values,dtype=float)[None,:])[0])

    def describe(self):
        return {'estimator':self.name, 'training_count':self.training_count,
                'features':self.input_width,'parameters':self.parameters}
