#/*##########################################################################
#
# The PyMca X-Ray Fluorescence Toolkit
#
# Copyright (c) 2004-2023 European Synchrotron Radiation Facility
#
# This file is part of the PyMca X-ray Fluorescence Toolkit developed at
# the ESRF.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#
#############################################################################*/
__author__ = "V. Armando Sole - ESRF"
__contact__ = "sole@esrf.fr"
__license__ = "MIT"
__copyright__ = "European Synchrotron Radiation Facility, Grenoble, France"
import itertools
import unittest
import os
import numpy

class testGefit(unittest.TestCase):
    def setUp(self):
        """
        import the module
        """
        try:
            from PyMca5.PyMcaMath.fitting import Gefit
            self.gefit = Gefit
        except Exception:
            self.gefit = None

    def gaussianPlusLinearBackground(self, param, t):
        dummy = 2.3548200450309493 * (t - param[3])/ param[4]
        return param[0] + param[1] * t +\
               param[2] * numpy.exp(-0.5 * dummy * dummy)

    def testGefitImport(self):
        self.assertTrue(self.gefit is not None)

    def testGefitLeastSquares(self):
        self.testGefitImport()
        x = numpy.arange(500.)
        originalParameters = numpy.array([10.5, 2, 1000.0, 200., 100],
                                         numpy.float64)
        fitFunction = self.gaussianPlusLinearBackground
        y = fitFunction(originalParameters, x)

        startingParameters = [0.0 ,1.0,900.0, 150., 90]
        fittedpar, chisq, sigmapar =self.gefit.LeastSquaresFit(fitFunction,
                                                     startingParameters,
                                                     xdata=x,
                                                     ydata=y,
                                                     sigmadata=None)
        for i in range(len(originalParameters)):
            self.assertTrue(abs(fittedpar[i] - originalParameters[i]) < 0.01)

    def testGefitUndefinedModel(self):
        # the model is not defined for a parameter of 2 or more, and the first
        # step from the start value goes there
        def model(parameters, x):
            if parameters[0] >= 2:
                return numpy.full(x.size, numpy.nan)
            return parameters[0] ** 3 * numpy.ones(x.size)

        x = numpy.arange(100.0)
        parameters, chisq, _ = self.gefit.LeastSquaresFit(
            model, [0.5], xdata=x, ydata=numpy.full(x.size, 3.0))
        self.assertAlmostEqual(parameters[0], 3 ** (1 / 3))
        self.assertAlmostEqual(chisq, 0)

    def testSpecfitMinimumWidth(self):
        from PyMca5.PyMcaMath.fitting import SpecfitFuns
        from PyMca5.PyMcaMath.fitting import SpecfitFunctions

        # a single high point is best described by a width of almost zero
        x = numpy.arange(100.0)
        y = numpy.zeros(100)
        y[50] = 100.0

        functions = SpecfitFunctions.SpecfitFunctions()
        start, constraints = functions.estimate_gauss(x, y, numpy.zeros(100))
        parameters = self.gefit.LeastSquaresFit(
            SpecfitFuns.gauss, start, xdata=x, ydata=y,
            sigmadata=numpy.ones(100), constrains=constraints)[0]
        self.assertGreaterEqual(parameters[2], 0.5)

    def testSpecfitStepUpEstimate(self):
        # steep edge: no peak found, the forced one is used
        from PyMca5.PyMcaMath.fitting import Specfit, SpecfitFunctions
        fit = Specfit.Specfit()
        fit.importfun(SpecfitFunctions.__file__)
        fit.configure(fittheory="Step Up", fitbkg="No Background",
                      ForcePeakPresence=1)
        fit.setdata(x=numpy.array([0, 1, 2, 3, 4, 5, 6, 7, 8, 9]),
                    y=numpy.array([0, 0, 0, 0, 0, 0.5, 1, 1, 1, 1]))
        fit.estimate()
        # Height, Position, FWHM
        self.assertTrue(abs(fit.paramlist[1]["estimation"] - 5.0) < 0.1)

    def _assertExactSolution(self, first, second, related, offset,
                             amplitudes=(20, 30, 100), linear=0):
        """
        The fit of two overlapping peaks on a constant background gives the exact
        solution of the least-squares problem, with and without analytical
        derivatives

        first, second - constraint of the peak areas (code, constrains[1],
                        constrains[2])

        related - derivatives of the three parameters with respect to the fitted
                  ones, with one row for each fitted parameter

        offset - values of the three parameters when the fitted ones are zero
        """
        self.testGefitImport()
        x = numpy.arange(100.)
        profiles = numpy.array([numpy.exp(-0.5 * ((x - 40) / 4.) ** 2),
                                numpy.exp(-0.5 * ((x - 52) / 4.) ** 2),
                                numpy.ones(100)])

        def model(param, t):
            return numpy.dot(param, profiles[:, t.astype(int)])

        def derivative(param, index, t):
            return profiles[index, t.astype(int)]

        y = model(amplitudes, x) + numpy.sin(x)
        related = numpy.array(related, dtype=float)
        matrix = numpy.dot(related, profiles).T
        solution = numpy.linalg.lstsq(matrix, y - model(offset, x), rcond=None)[0]
        expected = numpy.dot(solution, related) + offset
        covariance = numpy.linalg.inv(numpy.dot(matrix.T, matrix))
        expectedSigma = numpy.sqrt(numpy.diag(
            numpy.dot(related.T, numpy.dot(covariance, related))))
        # parameters at a limit
        expectedSigma[(related == 0).all(axis=0)] = numpy.nan

        constrains = numpy.transpose([first, second, (self.gefit.CFREE, 0, 0)])
        for start in (6.0, 11.0):
            for model_deriv in (None, derivative):
                fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                        model, [start, 10.0, 90.0],
                                        xdata=x, ydata=y,
                                        sigmadata=numpy.ones(100),
                                        constrains=constrains.tolist(),
                                        model_deriv=model_deriv,
                                        deltachi=1e-9, linear=linear)
                message = "start %s, analytical derivative %s" % \
                          (start, model_deriv is not None)
                numpy.testing.assert_allclose(fittedpar, expected, atol=1e-3,
                                              err_msg=message)
                numpy.testing.assert_allclose(sigmapar, expectedSigma, atol=1e-3,
                                              err_msg=message)

    def testGefitRelatedParameters(self):
        self.testGefitImport()
        free = (self.gefit.CFREE, 0, 0)
        self._assertExactSolution(free, (self.gefit.CFACTOR, 0, 1.2),
                                  [[1, 1.2, 0], [0, 0, 1]], [0, 0, 0])
        self._assertExactSolution(free, (self.gefit.CDELTA, 0, 8),
                                  [[1, 1, 0], [0, 0, 1]], [0, 8, 0])
        self._assertExactSolution(free, (self.gefit.CSUM, 0, 60),
                                  [[1, -1, 0], [0, 0, 1]], [0, 60, 0])

    def testGefitNegativeFactor(self):
        """
        The uncertainty is positive when the factor is negative
        """
        self.testGefitImport()
        self._assertExactSolution((self.gefit.CFREE, 0, 0),
                                  (self.gefit.CFACTOR, 0, -0.5),
                                  [[1, -0.5, 0], [0, 0, 1]], [0, 0, 0],
                                  amplitudes=(20, -10, 100))

    def testGefitPositiveParameter(self):
        """
        A positive parameter is zero when the solution without constraint is negative
        """
        self.testGefitImport()
        positive = (self.gefit.CPOSITIVE, 0, 0)
        free = (self.gefit.CFREE, 0, 0)
        self._assertExactSolution(positive, free, numpy.identity(3), [0, 0, 0])
        self._assertExactSolution(positive, free, [[0, 1, 0], [0, 0, 1]],
                                  [0, 0, 0], amplitudes=(-20, 30, 100))

    def testGefitPeakHeightAtZero(self):
        """
        The other parameters are fitted when the height of a peak becomes zero, so
        that its position and width have no influence on the model
        """
        self.testGefitImport()
        x = numpy.arange(100.)

        def model(param, t):
            peak = numpy.exp(-0.5 * ((t - param[2]) / param[3]) ** 2)
            return param[0] + param[1] * peak

        y = model([100, -20, 50, 5], x)
        fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                model,
                                [90.0, 10.0, 48.0, 6.0],
                                xdata=x,
                                ydata=y,
                                sigmadata=numpy.ones(100),
                                constrains=[[self.gefit.CFREE, self.gefit.CPOSITIVE,
                                             self.gefit.CFREE, self.gefit.CFREE],
                                            [0] * 4, [0] * 4],
                                deltachi=1e-9)
        self.assertEqual(fittedpar[1], 0)
        self.assertAlmostEqual(fittedpar[0], y.mean())
        self.assertTrue(numpy.isnan(sigmapar[1:]).all())

    def testGefitStepBeyondLimit(self):
        """
        The other parameters still have to adapt when a parameter starts at its limit
        and the fit would move it beyond the limit
        """
        self.testGefitImport()
        x = numpy.arange(5.)
        peak = numpy.array([0., 0., 1., 0., 0.])
        y = 100 - 5 * peak

        # The background starts too low, so that a positive peak improves the fit
        fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: param[0] + param[1] * peak,
                                [90.0, 0.0],
                                xdata=x,
                                ydata=y,
                                sigmadata=numpy.ones(5),
                                constrains=[[self.gefit.CFREE, self.gefit.CPOSITIVE],
                                            [0, 0], [0, 0]],
                                deltachi=1.1)
        self.assertEqual(fittedpar[1], 0)
        self.assertAlmostEqual(fittedpar[0], y.mean(), places=3)
        self.assertTrue(numpy.isnan(sigmapar[1]))

    def testGefitAllParametersAtZero(self):
        self.testGefitImport()
        x = numpy.arange(100.)
        for linear in (0, 1):
            fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: param[0] * numpy.ones(len(t)),
                                [1.0],
                                xdata=x,
                                ydata=-numpy.ones(100),
                                sigmadata=numpy.ones(100),
                                constrains=[[self.gefit.CPOSITIVE], [0], [0]],
                                linear=linear)
            self.assertEqual(fittedpar, [0.0])
            self.assertTrue(numpy.isnan(sigmapar[0]))

    def testGefitQuotedParameter(self):
        """
        A quoted parameter is at its limit when the solution without constraint is
        beyond the limit
        """
        self.testGefitImport()
        free = (self.gefit.CFREE, 0, 0)
        others = [[0, 1, 0], [0, 0, 1]]
        self._assertExactSolution((self.gefit.CQUOTED, 5, 100), free,
                                  numpy.identity(3), [0, 0, 0])
        self._assertExactSolution((self.gefit.CQUOTED, 5, 12), free,
                                  others, [12, 0, 0])
        self._assertExactSolution((self.gefit.CQUOTED, 5, 12), free,
                                  others, [5, 0, 0], amplitudes=(-20, 30, 100))

    def testGefitLinearRelatedParameters(self):
        """
        The linear fit subtracts the contribution of what is not fitted
        """
        self.testGefitImport()
        free = (self.gefit.CFREE, 0, 0)
        self._assertExactSolution(free, (self.gefit.CFACTOR, 0, 1.2),
                                  [[1, 1.2, 0], [0, 0, 1]], [0, 0, 0], linear=1)
        self._assertExactSolution(free, (self.gefit.CDELTA, 0, 8),
                                  [[1, 1, 0], [0, 0, 1]], [0, 8, 0], linear=1)
        self._assertExactSolution(free, (self.gefit.CSUM, 0, 60),
                                  [[1, -1, 0], [0, 0, 1]], [0, 60, 0], linear=1)

    def testGefitLinearLimits(self):
        self.testGefitImport()
        free = (self.gefit.CFREE, 0, 0)
        positive = (self.gefit.CPOSITIVE, 0, 0)
        quoted = (self.gefit.CQUOTED, 5, 12)
        others = [[0, 1, 0], [0, 0, 1]]
        self._assertExactSolution((self.gefit.CQUOTED, 5, 100), free,
                                  numpy.identity(3), [0, 0, 0], linear=1)
        self._assertExactSolution(quoted, free, others, [12, 0, 0], linear=1)
        self._assertExactSolution(quoted, free, others, [5, 0, 0],
                                  amplitudes=(-20, 30, 100), linear=1)
        self._assertExactSolution(positive, free, others, [0, 0, 0],
                                  amplitudes=(-20, 30, 100), linear=1)

    def testGefitIgnoredParameter(self):
        """
        The model does not receive the parameters that are ignored
        """
        self.testGefitImport()
        x = numpy.arange(100.)
        codes = [self.gefit.CFREE, self.gefit.CIGNORED, self.gefit.CFREE]
        for linear in (0, 1):
            fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: param[0] + param[1] * t,
                                [1.0, 5.0, 1.0],
                                xdata=x,
                                ydata=3 + 2 * x,
                                sigmadata=numpy.ones(100),
                                constrains=[codes, [0, 0, 0], [0, 0, 0]],
                                deltachi=1e-9,
                                linear=linear)
            numpy.testing.assert_allclose(fittedpar, [3, 0, 2], atol=1e-3)
            self.assertAlmostEqual(chisq, 0)
            self.assertTrue(numpy.isnan(sigmapar[1]))

    def testGefitQuotedStart(self):
        """
        A quoted parameter is fitted when its start value is outside its limits
        """
        self.testGefitImport()
        free = (self.gefit.CFREE, 0, 0)
        for linear in (0, 1):
            # the start values are 6 and 11
            self._assertExactSolution((self.gefit.CQUOTED, 15, 100), free,
                                      numpy.identity(3), [0, 0, 0], linear=linear)

    def testGefitLinearSeveralLimits(self):
        """
        The linear fit of overlapping peaks with positive areas gives the best of
        all solutions with some of the areas at zero, whatever the maximum number of
        iterations
        """
        self.testGefitImport()
        x = numpy.arange(60.)
        matrix = numpy.array([numpy.exp(-0.5 * ((x - position) / 5.) ** 2)
                              for position in (20, 26, 32, 38)]).T
        y = numpy.dot(matrix, [5, 5, 5, -15]) + numpy.sin(x)

        candidates = []
        for fitted in itertools.product([False, True], repeat=4):
            fitted = numpy.array(fitted)
            areas = numpy.zeros(4)
            if fitted.any():
                areas[fitted] = numpy.linalg.lstsq(matrix[:, fitted], y,
                                                   rcond=None)[0]
            if (areas >= 0).all():
                chisq = ((y - numpy.dot(matrix, areas)) ** 2).sum()
                candidates.append((chisq, areas.tolist()))
        expected = min(candidates)[1]

        constrains = [[self.gefit.CPOSITIVE] * 4, [0] * 4, [0] * 4]
        fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: numpy.dot(matrix, param),
                                [1.0] * 4,
                                xdata=x,
                                ydata=y,
                                sigmadata=numpy.ones(60),
                                constrains=constrains,
                                maxiter=1,
                                linear=1)
        numpy.testing.assert_allclose(fittedpar, expected, atol=1e-6)

    def testGefitChainedParameters(self):
        """
        A parameter can be related to a later parameter that is itself related to
        another one
        """
        self.testGefitImport()
        x = numpy.arange(50.)
        factor = self.gefit.CFACTOR
        for linear in (0, 1):
            # second = 2 * third, third = 3 * first
            constrains = [[self.gefit.CFREE, factor, factor], [0, 2, 0], [0, 2, 3]]
            fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: numpy.dot(param, [t ** 0, t, t ** 2]),
                                [1.0, 1.0, 1.0],
                                xdata=x,
                                ydata=2 + 12 * x + 6 * x ** 2,
                                sigmadata=numpy.ones(50),
                                constrains=constrains,
                                deltachi=1e-9,
                                linear=linear)
            numpy.testing.assert_allclose(fittedpar, [2, 12, 6], rtol=1e-6)
            numpy.testing.assert_allclose(sigmapar[1:],
                                          [6 * sigmapar[0], 3 * sigmapar[0]])

    def testGefitCircularParameters(self):
        self.testGefitImport()
        constrains = [[self.gefit.CFACTOR] * 2, [1, 0], [2, 3]]
        with self.assertRaises(ValueError):
            self.gefit.getparameters([1.0, 1.0], constrains)

    def testGefitUsesAllData(self):
        """
        The fit does not stop after an iteration that uses half of the data
        """
        self.testGefitImport()
        x = numpy.arange(100.)
        for maxiter in (1, 100):
            # the start value is the solution for the even data points
            fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: param[0] * numpy.ones(len(t)),
                                [1.0],
                                xdata=x,
                                ydata=numpy.where(x % 2, 3.0, 1.0),
                                sigmadata=numpy.ones(100),
                                maxiter=maxiter)
            self.assertAlmostEqual(fittedpar[0], 2, places=2)
            self.assertAlmostEqual(sigmapar[0], 0.1)

    def testGefitRejectedParameters(self):
        """
        The chi-square is the one of the returned parameters when the last
        parameters that were tried are rejected
        """
        self.testGefitImport()

        def model(param, t):
            # the minimum at 1 is a sharp corner: the fit steps over it
            distance = param[0] - 1
            return numpy.ones(len(t)) * (distance if distance > 0 else -3 * distance)

        x = numpy.arange(3.)
        y = -numpy.ones(3)
        fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                model, [1.0005], xdata=x, ydata=y,
                                sigmadata=numpy.ones(3))
        expected = ((y - model(fittedpar, x)) ** 2).sum() / 2
        self.assertAlmostEqual(chisq, expected)

    def testGefitFixedParameterUncertainty(self):
        """
        Fixed parameters have an uncertainty of zero, and also the parameters related
        to them
        """
        self.testGefitImport()
        x = numpy.arange(50.)
        for constraint in ((self.gefit.CFIXED, 0, 0), (self.gefit.CQUOTED, 3, 3)):
            for linear in (0, 1):
                fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: numpy.dot(param, [t ** 0, t, t ** 2]),
                                [1.0, 3.0, 6.0],
                                xdata=x,
                                ydata=2 + 3 * x + 6 * x ** 2,
                                sigmadata=numpy.ones(50),
                                constrains=numpy.transpose(
                                    [(self.gefit.CFREE, 0, 0),
                                     constraint,
                                     (self.gefit.CFACTOR, 1, 2)]).tolist(),
                                linear=linear)
                numpy.testing.assert_allclose(fittedpar, [2, 3, 6], atol=1e-3)
                numpy.testing.assert_allclose(sigmapar, [1 / numpy.sqrt(50), 0, 0])

    def testGefitStartValues(self):
        """
        The returned parameters fulfil the constraints, also when the start values do not
        fulfil them and the fit does not change them
        """
        self.testGefitImport()
        constrains = [[self.gefit.CPOSITIVE, self.gefit.CFACTOR,
                       self.gefit.CDELTA, self.gefit.CSUM],
                      [0, 0, 0, 0],
                      [0, 2, 3, 10]]
        fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                lambda param, t: numpy.zeros(len(t)),
                                [-7.0, 1.0, 1.0, 1.0],
                                xdata=numpy.arange(20.),
                                ydata=numpy.ones(20),
                                sigmadata=numpy.ones(20),
                                constrains=constrains)
        numpy.testing.assert_allclose(fittedpar, [0, 0, 3, 10])

    def testGefitLinearNoInfluence(self):
        """
        The linear fit keeps the start value of a parameter without influence on the
        model. Its uncertainty is not defined.
        """
        self.testGefitImport()
        x = numpy.arange(20.)
        for code in (self.gefit.CFREE, self.gefit.CPOSITIVE):
            constrains = [[code, self.gefit.CFREE], [0, 0], [0, 0]]
            fittedpar, chisq, sigmapar = self.gefit.LeastSquaresFit(
                                    lambda param, t: 0 * param[0] + param[1] * t,
                                    [7.0, 1.0],
                                    xdata=x,
                                    ydata=3 * x,
                                    sigmadata=numpy.ones(20),
                                    constrains=constrains,
                                    linear=1)
            numpy.testing.assert_allclose(fittedpar, [7, 3])
            self.assertTrue(numpy.isnan(sigmapar[0]))
            self.assertTrue(sigmapar[1] > 0)

    def testGefitJacobian(self):
        """
        The Jacobian contains the derivatives with respect to the fitted parameters,
        at the returned parameters
        """
        self.testGefitImport()
        x = numpy.arange(100.)

        def derivative(param, index, t):
            # background, position and areas of two peaks, 20 channels apart
            first = numpy.exp(-0.5 * ((t - param[1]) / 5) ** 2)
            second = numpy.exp(-0.5 * ((t - param[1] - 20) / 5) ** 2)
            return [numpy.ones(len(t)),
                    (param[2] * first * (t - param[1]) +
                     param[3] * second * (t - param[1] - 20)) / 25,
                    first,
                    second][index]

        def model(param, t):
            return param[0] + param[2] * derivative(param, 2, t) + \
                   param[3] * derivative(param, 3, t)

        # the second area is half of the first one and the background is negative
        y = model([-1, 41, 100, 50], x)
        constrains = [[self.gefit.CPOSITIVE, self.gefit.CFREE, self.gefit.CFREE,
                       self.gefit.CFACTOR], [0, 0, 0, 2], [0, 0, 0, 0.5]]
        for linear, position in ((0, self.gefit.CFREE), (1, self.gefit.CFIXED)):
            constrains[0][1] = position
            for model_deriv in (None, derivative):
                for fulloutput in (0, 1):
                    output = self.gefit.LeastSquaresFit(
                                        model, [1.0, 40.0, 80.0, 40.0],
                                        xdata=x, ydata=y,
                                        sigmadata=numpy.ones(100),
                                        constrains=constrains,
                                        model_deriv=model_deriv,
                                        fulloutput=fulloutput,
                                        linear=linear,
                                        jacobian=True)
                    self.assertEqual(len(output), 6 if fulloutput else 4)
                    fittedpar, sigmapar, jacobian = output[0], output[2], output[-1]

                    expected = numpy.array([derivative(fittedpar, i, x)
                                            for i in range(4)]).T
                    expected[:, 2] += 0.5 * expected[:, 3]
                    fitted = [0, 2] if position == self.gefit.CFIXED else [0, 1, 2]
                    expected = expected[:, fitted]
                    numpy.testing.assert_allclose(jacobian, expected, atol=1e-4)

                    # the background is at its limit
                    self.assertEqual(fittedpar[0], 0)
                    self.assertTrue(numpy.isnan(sigmapar[0]))

    def testGefitJacobianNeedsNoExtraDerivatives(self):
        # The fit has already calculated the Jacobian, so asking for it must
        # not add calls of the derivative function
        x = numpy.arange(10.0)
        evaluated = []

        def line(p, x):
            return p[0] + p[1] * x

        def derivative(p, index, x):
            evaluated.append(index)
            return x ** index

        # the result of the fit and the number of derivative calls
        def fit(data, **kw):
            evaluated.clear()
            result = self.gefit.LeastSquaresFit(
                line, [0.0, 0.0], xdata=x, ydata=data, sigmadata=numpy.ones(10),
                model_deriv=derivative, **kw)
            return result, len(evaluated)

        cases = {
            # the derivatives of a linear model are the same for all parameters
            "linear": (2 + 3 * x, {"linear": 1}),
            # nothing to fit: the best values are beyond the limits
            "at limits": (-2 - 3 * x, {"constrains": [[1, 1], [0, 0], [0, 0]]}),
        }
        for name, (data, kw) in cases.items():
            with self.subTest(name):
                _, without = fit(data, **kw)
                result, with_jacobian = fit(data, jacobian=True, **kw)
                self.assertEqual(with_jacobian, without)
                numpy.testing.assert_allclose(result[-1], numpy.array([x ** 0, x]).T)

def getSuite(auto=True):
    testSuite = unittest.TestSuite()
    if auto:
        testSuite.addTest(\
            unittest.TestLoader().loadTestsFromTestCase(testGefit))
    else:
        # use a predefined order
        testSuite.addTest(testGefit("testGefitImport"))
        testSuite.addTest(testGefit("testGefitLeastSquares"))
        testSuite.addTest(testGefit("testGefitRelatedParameters"))
        testSuite.addTest(testGefit("testGefitNegativeFactor"))
        testSuite.addTest(testGefit("testGefitPositiveParameter"))
        testSuite.addTest(testGefit("testGefitPeakHeightAtZero"))
        testSuite.addTest(testGefit("testGefitStepBeyondLimit"))
        testSuite.addTest(testGefit("testGefitAllParametersAtZero"))
        testSuite.addTest(testGefit("testGefitQuotedParameter"))
        testSuite.addTest(testGefit("testGefitLinearRelatedParameters"))
        testSuite.addTest(testGefit("testGefitLinearLimits"))
        testSuite.addTest(testGefit("testGefitIgnoredParameter"))
        testSuite.addTest(testGefit("testGefitQuotedStart"))
        testSuite.addTest(testGefit("testGefitLinearSeveralLimits"))
        testSuite.addTest(testGefit("testGefitChainedParameters"))
        testSuite.addTest(testGefit("testGefitCircularParameters"))
        testSuite.addTest(testGefit("testGefitUsesAllData"))
        testSuite.addTest(testGefit("testGefitRejectedParameters"))
        testSuite.addTest(testGefit("testGefitUndefinedModel"))
        testSuite.addTest(testGefit("testGefitFixedParameterUncertainty"))
        testSuite.addTest(testGefit("testGefitStartValues"))
        testSuite.addTest(testGefit("testGefitLinearNoInfluence"))
        testSuite.addTest(testGefit("testSpecfitMinimumWidth"))
        testSuite.addTest(testGefit("testGefitJacobian"))
        testSuite.addTest(testGefit("testGefitJacobianNeedsNoExtraDerivatives"))
        testSuite.addTest(testGefit("testSpecfitStepUpEstimate"))
    return testSuite

def test(auto=False):
    unittest.TextTestRunner(verbosity=2).run(getSuite(auto=auto))

if __name__ == '__main__':
    test()
