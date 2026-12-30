#/*##########################################################################
#
# The PyMca X-Ray Fluorescence Toolkit
#
# Copyright (c) 2004-2025 European Synchrotron Radiation Facility
#
# This file is part of the PyMca X-ray Fluorescence Toolkit developed at
# the ESRF by the Software group.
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
__author__ = "V.A. Sole - ESRF Data Analysis"
__contact__ = "sole@esrf.fr"
__license__ = "MIT"
__copyright__ = "European Synchrotron Radiation Facility, Grenoble, France"
import numpy
from numpy.linalg import inv
import time
# codes understood by the routine
CFREE       = 0
CPOSITIVE   = 1
CQUOTED     = 2
CFIXED      = 3
CFACTOR     = 4
CDELTA      = 5
CSUM        = 6
CIGNORED    = 7

ONED = 0

def LeastSquaresFit(model, parameters0, data=None, maxiter = 100,constrains=None,
                        weightflag = 0,model_deriv=None,deltachi=None,fulloutput=0,
                        xdata=None,ydata=None,sigmadata=None,linear=None,jacobian=False):
    """
    Typical use:

    LeastSquaresFit(model_function, parameters, xdata=xvalues, ydata=yvalues)

        model_function - it has the form model_function(parameters, x) where parameters is a sequence
                         containing the parameters to be refined and x is the array of values in which
                         the function is to be evaluated.

        parameters - sequence with the initial values to be refined

        xdata - array with the x axis data points

        ydata - array with the y axis data points

    Additional keywords:

        sigmadata - array with the uncertainties associated to ydata (default is sqrt(y) )

        weightflag - 0 Means no weighted fit 1 means weighted fit

        constrains - if provided, it is a 2D sequence of dimension (3, n_parameters) where, for each
                     parameter denoted by the index i, the meaning is

                     constrains[0][i] -> 0 - Free (Gefit.CFREE)
                                         1 - Positive (Gefit.CPOSITIVE)
                                         2 - Quoted (Gefit.CQUOTED)
                                         3 - Fixed (Gefit.CFIXED)
                                         4 - Factor (Gefit.CFACTOR)
                                         5 - Delta (Gefit.CDELTA)
                                         6 - Sum (Gefit.CSUM)


                     constrains[1][i] -> Ignored if constrains[0][i] is 0, 1, 3
                                         Min value of the parameter if constrains[0][i] is Gefit.CQUOTED
                                         Index of fitted parameter to which it is related

                     constrains[2][i] -> Ignored if constrains[0][i] is 0, 1, 3
                                         Max value of the parameter if constrains[0][i] is Gefit.CQUOTED
                                         Factor to apply to related parameter with index constrains[1][i]
                                         Difference with parameter with index constrains[1][i]
                                         Sum obtained when adding parameter with index constrains[1][i]

        model_deriv - function providing the derivatives of the fitting function respect to the fitted parameters.
                      It will be called as model_deriv(parameters, index, x) where parameters are the current values
                      of the fitting parameters, index is the fitting parameter index of which the the derivative has
                      to be provided in the supplied array of x points.

        linear - Flag to indicate a linear fit instead of a non-linear. Default is non-linear fit (=false)

        maxiter - Maximum number of iterations (default is 100)

        jacobian - if True, the Jacobian is added to the end of the output (default is False)

    Output:

        fitted_parameters, reduced_chi_square, uncertainties

        The uncertainty is 0 for fixed parameters, because their value is given. It is NaN when it is
        not defined: for ignored parameters, for parameters that end at a limit and for parameters
        without influence on the model, like the position of a peak with a height of 0.

        The Jacobian is an array of shape (n_points, n_fitted) with the derivatives of the model
        with respect to the fitted parameters, at the returned parameter values. The fitted
        parameters are the free, positive and quoted ones (unless the limits are equal), in the
        order of the parameters. A derivative includes the effect of the parameters related to
        the fitted one. A parameter that ends at a limit also has a column, although its
        uncertainty is NaN.

    """
    if constrains is None:
        constrains = []
    parameters = numpy.asarray(parameters0, dtype=numpy.float64)

    if linear is None:linear=0
    if deltachi is None:
        deltachi = 0.01

    if ONED:
      data0 = numpy.array(data)
      x = data0[0:2,0]
    #import SimplePlot
    #SimplePlot.plot([data[:,0],data[:,1]],yname='Received data')
    else:
        if xdata is None:
            x=numpy.array([y[0] for y in data])
        else:
            x=xdata

    if linear:
           return LinearLeastSquaresFit(model,parameters,
                                        data,maxiter,
                                        constrains,weightflag,model_deriv=model_deriv,
                                        deltachi=deltachi,
                                        fulloutput=fulloutput,
                                        xdata=xdata,
                                        ydata=ydata,
                                        sigmadata=sigmadata,
                                        jacobian=jacobian)
    elif len(constrains) == 0:
        try:
            model(parameters,x)

            constrains = [[],[],[]]

            for i in range(len(parameters0)):
                constrains[0].append(0)
                constrains[1].append(0)
                constrains[2].append(0)
            return RestreinedLeastSquaresFit(model,parameters,
                                    data,maxiter,
                                    constrains,weightflag,
                                    model_deriv=model_deriv,
                                    deltachi=deltachi,
                                    fulloutput=fulloutput,
                                    xdata=xdata,
                                    ydata=ydata,
                                    sigmadata=sigmadata,
                                    jacobian=jacobian)
        except TypeError:
            print("You should reconsider how to write your function")
            raise TypeError("You should reconsider how to write your function")
    else:
        return RestreinedLeastSquaresFit(model,parameters,
                                data,maxiter,
                                constrains,weightflag,model_deriv=model_deriv,
                                deltachi=deltachi,
                                fulloutput=fulloutput,
                                xdata=xdata,
                                ydata=ydata,
                                sigmadata=sigmadata,
                                jacobian=jacobian)

def LinearLeastSquaresFit(model0,parameters0,data0,maxiter,
                                constrains0,weightflag,model_deriv=None,deltachi=0.01,fulloutput=0,
                                    xdata=None,
                                    ydata=None,
                                    sigmadata=None,
                                    jacobian=False):
    #get the codes:
    # 0 = Free       1 = Positive     2 = Quoted
    # 3 = Fixed      4 = Factor       5 = Delta
    # 6 = Sum        7 = ignored
    constrains = [[],[],[]]
    if len(constrains0) == 0:
        for i in range(len(parameters0)):
            constrains[0].append(0)
            constrains[1].append(0)
            constrains[2].append(0)
    else:
        for i in range(len(parameters0)):
            constrains[0].append(constrains0[0][i])
            constrains[1].append(constrains0[1][i])
            constrains[2].append(constrains0[2][i])

    for i in range(len(parameters0)):
        if type(constrains[0][i]) == type('string'):
            #get the number
            if   constrains[0][i] == "FREE":
                 constrains[0][i] = CFREE
            elif constrains[0][i] == "POSITIVE":
                 constrains[0][i] = CPOSITIVE
            elif constrains[0][i] == "QUOTED":
                 constrains[0][i] = CQUOTED
            elif constrains[0][i] == "FIXED":
                 constrains[0][i] = CFIXED
            elif constrains[0][i] == "FACTOR":
                 constrains[0][i] = CFACTOR
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "DELTA":
                 constrains[0][i] = CDELTA
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "SUM":
                 constrains[0][i] = CSUM
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "IGNORED":
                 constrains[0][i] = CIGNORED
            elif constrains[0][i] == "IGNORE":
                 constrains[0][i] = CIGNORED
            else:
               #I should raise an exception
                #constrains[0][i] = 0
                raise ValueError("Unknown constraint %s" % constrains[0][i])

    # make a local copy of the function for an easy speed up ...
    model = model0
    parameters = _start_parameters(parameters0, constrains)

    if data0 is not None:
        selfx = numpy.array([x[0] for x in data0])
        selfy = numpy.array([x[1] for x in data0])
    else:
        selfx = xdata
        selfy = ydata

    selfweight = numpy.ones(selfy.shape,numpy.float64)

    # nr0 = len(selfy)
    if data0 is not None:
        nc =  len(data0[0])
    else:
        if sigmadata is None:
            nc = 2
        else:
            nc = 3

    if weightflag == 1:
        if nc == 3:
            #dummy = abs(data[0:nr0:inc,2])
            if data0 is not None:
                dummy = abs(numpy.array([x[2] for x in data0]))
            else:
                dummy = abs(numpy.array(sigmadata))
            selfweight = 1.0 / (dummy + numpy.equal(dummy,0))
            selfweight = selfweight * selfweight
        else:
            selfweight = 1.0 / (abs(selfy) + numpy.equal(abs(selfy),0))

    #linear fit, use at own risk since there is no check for the
    #function being linear on its parameters.
    x=selfx
    y=selfy
    weight = selfweight

    chisq0, alpha0, beta,\
    n_free, free_index, noigno, fitparam, derivfactor, deriv = _chisq_alpha_beta(
                                             model,parameters,
                                             x,y,weight,constrains,model_deriv=model_deriv)

    limits = [_parameter_limits(constrains, i) for i in free_index]
    fittedpar, fitted, niter = _solve_linear_with_limits(alpha0, beta[0], fitparam,
                                                         limits)

    alpha0 = alpha0[numpy.ix_(fitted, fitted)]

    newpar = parameters.copy()
    for i in range(n_free):
        newpar[free_index[i]] = fittedpar[i]

    newpar=numpy.array(getparameters(newpar,constrains))

    # the model does not receive the ignored parameters
    yfit = model(numpy.take(newpar,noigno),x)
    chisq = (weight * pow(y-yfit , 2)).sum()

    # parameters that stay at a limit are not fitted: their uncertainty is not defined
    sigma0 = numpy.full(n_free, numpy.nan)
    if fitted:
        sigma0[fitted] = numpy.sqrt(abs(numpy.diag(inv(alpha0))))
    sigmapar = getsigmaparameters(newpar,sigma0,constrains)
    lastdeltachi = chisq

    output = newpar.tolist(), chisq/(len(y)-len(fitted)), sigmapar.tolist()
    if fulloutput:
        output += niter, lastdeltachi
    if jacobian:
        # the derivatives of a linear model do not depend on the parameters
        output += deriv.T,

    return output

def RestreinedLeastSquaresFit(model0,parameters0,data0,maxiter,
                constrains0,weightflag,model_deriv=None,deltachi=0.01,fulloutput=0,
                                    xdata=None,
                                    ydata=None,
                                    sigmadata=None,
                                    jacobian=False):
    #get the codes:
    # 0 = Free       1 = Positive     2 = Quoted
    # 3 = Fixed      4 = Factor       5 = Delta
    # 6 = Sum        7 = ignored
    constrains=[[],[],[]]

    for i in range(len(parameters0)):
        constrains[0].append(constrains0[0][i])
        constrains[1].append(constrains0[1][i])
        constrains[2].append(constrains0[2][i])

    for i in range(len(parameters0)):
        if type(constrains[0][i]) == type('string'):
            #get the number
            if   constrains[0][i] == "FREE":
                 constrains[0][i] = CFREE
            elif constrains[0][i] == "POSITIVE":
                 constrains[0][i] = CPOSITIVE
            elif constrains[0][i] == "QUOTED":
                 constrains[0][i] = CQUOTED
            elif constrains[0][i] == "FIXED":
                 constrains[0][i] = CFIXED
            elif constrains[0][i] == "FACTOR":
                 constrains[0][i] = CFACTOR
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "DELTA":
                 constrains[0][i] = CDELTA
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "SUM":
                 constrains[0][i] = CSUM
                 constrains[1][i] = int(constrains[1][i])
            elif constrains[0][i] == "IGNORED":
                 constrains[0][i] = CIGNORED
            elif constrains[0][i] == "IGNORE":
                 constrains[0][i] = CIGNORED
            else:
               #I should raise an exception
                #constrains[0][i] = 0
                raise ValueError("Unknown constraint %s" % constrains[0][i])

    # make a local copy of the function for an easy speed up ...
    model = model0
    parameters = _start_parameters(parameters0, constrains)

    if ONED:
        data = numpy.array(data0)
        x = data[1:2,0]

    fittedpar = parameters.copy()
    flambda = 0.001
    iiter = maxiter
    niter = 0

    if ONED:
        selfx = data [:,0]
        selfy = data [:,1]
    else:
        if data0 is not None:
            selfx = numpy.array([x[0] for x in data0])
            selfy = numpy.array([x[1] for x in data0])
        else:
            selfx = xdata
            selfy = ydata

    selfweight = numpy.ones(selfy.shape,numpy.float64)

    if ONED:
        nr0, nc = data.shape
    else:
        nr0 = len(selfy)

        if data0 is not None:
            nc =  len(data0[0])
        else:
            if sigmadata is None:
                nc = 2
            else:
                nc = 3

    if weightflag == 1:
            if nc == 3:
                #dummy = abs(data[0:nr0:inc,2])
                if ONED:
                    dummy = abs(data [:,2])
                else:
                    if data0 is not None:
                        dummy = abs(numpy.array([x[2] for x in data0]))
                    else:
                        dummy = abs(numpy.array(sigmadata))
                selfweight = 1.0 / (dummy + numpy.equal(dummy,0))
                selfweight = selfweight * selfweight
            else:
                selfweight = 1.0 / (abs(selfy) + numpy.equal(abs(selfy),0))

    n_param = len(parameters)
    index = numpy.arange(0,nr0,2)

    while (iiter > 0):
        niter = niter + 1

        # half of the data in the first iteration, which is never the last one
        half = (niter < 2) and (maxiter > 1) and (n_param*3 < nr0)
        if half:
                x=numpy.take(selfx,index)
                y=numpy.take(selfy,index)
                weight=numpy.take(selfweight,index)
        else:
                x=selfx
                y=selfy
                weight = selfweight

        chisq0, alpha0, beta,\
        n_free, free_index, noigno, fitparam, derivfactor, deriv = _chisq_alpha_beta(
                                                 model,fittedpar,
                                                 x,y,weight,constrains,model_deriv=model_deriv)
        if half:
            deriv = None

        # A parameter stays at its limit when the fit would move it beyond the limit.
        # The other parameters are fitted without it.
        fitted = []
        for i in range(n_free):
            low, high = _parameter_limits(constrains, free_index[i])
            if (fitparam[i] <= low and beta[0, i] <= 0) or \
               (fitparam[i] >= high and beta[0, i] >= 0):
                continue
            # no influence on the model, e.g. the position of a peak with height 0
            if alpha0[i, i] == 0:
                continue
            fitted.append(i)

        if not fitted:
            chisq = chisq0
            lastdeltachi = 0.0
            if not half:
                break

            iiter = iiter - 1
            continue

        alpha0 = alpha0[numpy.ix_(fitted, fitted)]
        nr, nc = alpha0.shape

        flag = 0
        lastdeltachi = chisq0
        while flag == 0:
            newpar = parameters.copy()
            alpha = alpha0 + flambda * numpy.identity(nr) * alpha0
            deltapar = numpy.zeros((1, n_free), numpy.float64)
            deltapar[0, fitted] = numpy.dot(beta[0, fitted], inv(alpha))

            pwork = numpy.zeros(deltapar.shape, numpy.float64)
            clipped = False
            for i in range(n_free):
                low, high = _parameter_limits(constrains, free_index[i])
                value = fitparam [i] + deltapar [0] [i]
                pwork [0] [i] = min(max(value, low), high)
                if pwork [0] [i] != value:
                    clipped = True
                newpar [free_index[i]] = pwork [0] [i]

            newpar=numpy.array(getparameters(newpar,constrains))
            workpar = numpy.take(newpar,noigno)
            #yfit = model(workpar.tolist(), x)
            yfit = model(workpar,x)
            chisq = (weight * pow(y-yfit, 2)).sum()

            if numpy.isnan(chisq) or chisq > chisq0:
                # these parameters are rejected
                chisq = chisq0
                flambda = flambda * 10.0
                if flambda > 1000:
                    flag = 1
                    if half:
                        flambda = 0.001
                    else:
                        iiter = 0
            else:
                flag = 1
                fittedpar = newpar.copy()
                # the derivatives belong to the previous parameters
                deriv = None
                lastdeltachi = (chisq0-chisq)/(chisq0+(chisq0==0))

                # the other parameters still have to adapt to the ones that were
                # stopped at a limit
                if (lastdeltachi < deltachi) and not clipped and not half:
                    iiter = 0
                chisq0 = chisq
                flambda = flambda / 10.0
                #print "iter = ",iter,"chisq = ", chisq
        iiter = iiter - 1

    # parameters that stay at a limit are not fitted: their uncertainty is not defined
    sigma0 = numpy.full(n_free, numpy.nan)
    if fitted:
        sigma0[fitted] = numpy.sqrt(abs(numpy.diag(inv(alpha0))))
    sigmapar = getsigmaparameters(fittedpar,sigma0,constrains)

    output = fittedpar.tolist(), chisq/(len(y)-len(fitted)), sigmapar.tolist()
    if fulloutput:
        output += niter, lastdeltachi
    if jacobian:
        if deriv is None:
            deriv = _model_derivatives(model, fittedpar, x, constrains, free_index,
                                       noigno, model_deriv)
        output += deriv.T,

    return output

def ChisqAlphaBeta(model0, parameters, x,y,weight, constrains,model_deriv=None,linear=None):
    return _chisq_alpha_beta(model0, parameters, x, y, weight, constrains,
                             model_deriv=model_deriv, linear=linear)[:-1]

def _chisq_alpha_beta(model0, parameters, x, y, weight, constrains, model_deriv=None,
                      linear=None):
    """
    The result of ChisqAlphaBeta and the derivatives of _model_derivatives
    """
    if linear is None:linear=0
    model = model0
    #nr0, nc = data.shape
    n_param = len(parameters)
    n_free = 0
    fitparam=[]
    free_index=[]
    noigno = []
    derivfactor = []
    for i in range(n_param):
        if constrains[0] [i] != CIGNORED:
            noigno.append(i)
        if constrains[0] [i] == CFREE:
            fitparam.append(parameters [i])
            derivfactor.append(1.0)
            free_index.append(i)
            n_free += 1
        elif constrains[0] [i] == CPOSITIVE:
            fitparam.append(abs(parameters[i]))
            derivfactor.append(1.0)
            #fitparam.append(numpy.sqrt(abs(parameters[i])))
            #derivfactor.append(2.0*numpy.sqrt(abs(parameters[i])))
            free_index.append(i)
            n_free += 1
        elif constrains[0] [i] == CQUOTED:
            pmax=max(constrains[1] [i],constrains[2] [i])
            pmin=min(constrains[1] [i],constrains[2] [i])
            if ((pmax-pmin) > 0) & \
               (parameters[i] <= pmax) & \
               (parameters[i] >= pmin):
                fitparam.append(parameters[i])
                derivfactor.append(1.0)
                free_index.append(i)
                n_free += 1
            elif (pmax-pmin) > 0:
                print("WARNING: Quoted parameter outside boundaries")
                print("Initial value = %f" % parameters[i])
                print("Limits are %f and %f" % (pmin, pmax))
                print("Parameter will be kept at its starting value")

    fitparam = numpy.array(fitparam, numpy.float64)
    alpha = numpy.zeros((n_free, n_free),numpy.float64)
    beta = numpy.zeros((1,n_free),numpy.float64)

    pwork = parameters.copy()
    for i in range(n_free):
        pwork [free_index[i]] = fitparam [i]

    if n_free == 0:
        raise ValueError("No free parameters to fit")

    deriv = _model_derivatives(model, pwork, x, constrains, free_index, noigno,
                               model_deriv)
    nr = deriv.shape[1]

    if linear:
        pseudobetahelp = weight * y
    else:
        newpar = getparameters(pwork.tolist(),constrains)
        newpar = numpy.take(newpar,noigno)
        yfit = model(newpar, x)
        deltay = y - yfit
        help0 = weight * deltay

    for i in range(n_free):
        derivi = numpy.resize(deriv [i,:], (1,nr))

        if linear:
            if i==0:
                beta = numpy.resize(numpy.sum((pseudobetahelp * derivi),1),(1,1))
            else:
                beta = numpy.concatenate((beta, numpy.resize(numpy.sum((pseudobetahelp * derivi),1),(1,1))), 1)
        else:
            help1 = numpy.resize(numpy.sum((help0 * derivi),1),(1,1))
            if i == 0:
                beta = help1
            else:
                beta = numpy.concatenate((beta, help1), 1)

        help1 = numpy.inner(deriv,weight*derivi)
        if i == 0:
            alpha = help1
        else:
            alpha = numpy.concatenate((alpha, help1),1)

    if linear:
        #not used
        chisq = 0.0
    else:
        chisq = (help0 * deltay).sum()

    return chisq, alpha, beta, \
           n_free, free_index, noigno, fitparam, derivfactor, deriv

def _model_derivatives(model, parameters, x, constrains, free_index, noigno,
                       model_deriv=None):
    """
    Derivatives of the model with respect to the fitted parameters

    free_index, noigno - from ChisqAlphaBeta

    Returns an array of shape (n_fitted, n_points)
    """

    deriv = numpy.zeros((len(free_index), x.shape[0]), numpy.float64)
    pwork = numpy.array(parameters, dtype=numpy.float64)

    for row, i in enumerate(free_index):
        if model_deriv is None:
            value = pwork[i]
            delta = abs(value + (value == 0)) * 0.00001

            # one-sided derivative at a limit
            low, high = _parameter_limits(constrains, i)
            low = max(value - delta, low)
            high = min(value + delta, high)

            pwork[i] = high
            f1 = model(numpy.take(getparameters(pwork.tolist(), constrains), noigno), x)

            pwork[i] = low
            f2 = model(numpy.take(getparameters(pwork.tolist(), constrains), noigno), x)

            pwork[i] = value
            derivative = (f1 - f2) / (high - low)
        else:
            # the parameters related to the fitted one contribute to the derivative
            work = numpy.array(getparameters(pwork.tolist(), constrains))

            derivative = 0.0
            for index, factor in _parameter_derivatives(constrains, i):
                derivative = derivative + factor * model_deriv(work, index, x)

        deriv[row] = numpy.resize(derivative, x.shape[0])

    return deriv

def _parameter_limits(constrains, index):
    """
    Lowest and highest value of a fitted parameter
    """
    if constrains[0][index] == CPOSITIVE:
        return 0.0, numpy.inf
    if constrains[0][index] == CQUOTED:
        return min(constrains[1][index], constrains[2][index]), \
               max(constrains[1][index], constrains[2][index])
    return -numpy.inf, numpy.inf

def _solve_linear_with_limits(alpha, beta, start, limits):
    """
    Solution of a linear least-squares problem with limits (active set method)

    alpha, beta - from ChisqAlphaBeta for the start values

    start - values within the limits

    limits - lowest and highest value of each parameter

    Returns the solution, the indices of the parameters that are not at a limit and
    the number of iterations
    """

    solution = numpy.array(start, dtype=numpy.float64)
    # parameters without influence on the model cannot be fitted
    limited = {i for i in range(len(solution)) if alpha[i, i] == 0}
    niter = 0

    # each iteration changes the set of parameters at a limit: rounding errors could
    # prevent the end of the loop
    while niter < 10 * len(solution):
        niter += 1
        fitted = [i for i in range(len(solution)) if i not in limited]

        gradient = beta - numpy.dot(alpha, solution - start)

        step = numpy.zeros(len(solution), numpy.float64)
        if fitted:
            step[fitted] = numpy.dot(gradient[fitted],
                                     inv(alpha[numpy.ix_(fitted, fitted)]))

        # stop at the first limit on the way to the solution
        fraction = 1.0
        reached = None
        for i in fitted:
            low, high = limits[i]
            if low <= solution[i] + step[i] <= high:
                continue
            limit = low if step[i] < 0 else high
            if reached is None or (limit - solution[i]) / step[i] < fraction:
                fraction = (limit - solution[i]) / step[i]
                reached = i, limit

        solution += fraction * step

        if reached is not None:
            solution[reached[0]] = reached[1]
            limited.add(reached[0])
            continue

        # release the parameter that improves the fit most when it leaves its limit
        gradient = beta - numpy.dot(alpha, solution - start)
        rounding = 1e-10 * (abs(beta) + numpy.dot(abs(alpha), abs(solution - start)))
        inwards = {i: abs(gradient[i]) / numpy.sqrt(alpha[i, i]) for i in limited
                   if (solution[i] == limits[i][0] and gradient[i] > rounding[i]) or
                      (solution[i] == limits[i][1] and gradient[i] < -rounding[i])}

        if not inwards:
            break
        limited.remove(max(inwards, key=inwards.get))

    return solution, fitted, niter

def _start_parameters(parameters, constrains):
    """
    Start values that fulfil the constraints. A positive or quoted parameter outside its
    limits starts at the nearest limit.
    """

    parameters = numpy.array(parameters, dtype=numpy.float64)
    for i in range(len(parameters)):
        if constrains[0][i] in (CPOSITIVE, CQUOTED):
            low, high = _parameter_limits(constrains, i)
            parameters[i] = min(max(parameters[i], low), high)

    return numpy.array(getparameters(parameters, constrains))

def _sort_related_parameters(constrains):
    """
    Indices of the parameters with a factor, delta or sum constraint, each one after
    the parameter to which it is related
    """

    remaining = [i for i in range(len(constrains[0]))
                 if constrains[0][i] in (CFACTOR, CDELTA, CSUM)]
    ordered = []
    while remaining:
        ready = [i for i in remaining if int(constrains[1][i]) not in remaining]
        if not ready:
            raise ValueError("Circular constraints between parameters %s" % remaining)
        ordered += ready
        remaining = [i for i in remaining if i not in ready]

    return ordered

def _parameter_derivatives(constrains, index):
    """
    Derivatives of the parameters with respect to a fitted parameter

    Returns pairs of a parameter index and its derivative, for the fitted parameter
    itself and for the parameters related to it by a factor, delta or sum constraint
    """

    related = {index: 1.0}

    for i in _sort_related_parameters(constrains):
        code = constrains[0][i]
        reference = int(constrains[1][i])
        if reference in related:
            factor = {CFACTOR: constrains[2][i], CDELTA: 1.0, CSUM: -1.0}[code]
            related[i] = factor * related[reference]

    return list(related.items())

def getparameters(parameters,constrains):
    # 0 = Free       1 = Positive     2 = Quoted
    # 3 = Fixed      4 = Factor       5 = Delta
    newparam=[]

    #first I make the free parameters
    #because the quoted ones put troubles
    for i in range(len(constrains [0])):
        if constrains[0][i] == CFREE:
            newparam.append(parameters[i])
        elif constrains[0][i] == CPOSITIVE:
            #newparam.append(parameters[i] * parameters[i])
            newparam.append(abs(parameters[i]))
        elif constrains[0][i] == CQUOTED:
            newparam.append(parameters[i])
        elif abs(constrains[0][i]) == CFIXED:
            newparam.append(parameters[i])
        elif constrains[0][i] == CIGNORED:
            newparam.append(0)
        else:
            newparam.append(parameters[i])

    for i in _sort_related_parameters(constrains):
        if constrains[0][i] == CFACTOR:
            newparam[i] = constrains[2][i]*newparam[int(constrains[1][i])]
        elif constrains[0][i] == CDELTA:
            newparam[i] = constrains[2][i]+newparam[int(constrains[1][i])]
        elif constrains[0][i] == CSUM:
            newparam[i] = constrains[2][i]-newparam[int(constrains[1][i])]

    return newparam

def getsigmaparameters(parameters,sigma0,constrains):
    # 0 = Free       1 = Positive     2 = Quoted
    # 3 = Fixed      4 = Factor       5 = Delta
    n_free = 0
    sigma_par = numpy.zeros(parameters.shape,numpy.float64)

    for i in range(len(constrains [0])):
        if constrains[0][i] == CFREE:
            sigma_par [i] = sigma0[n_free]
            n_free += 1
        elif constrains[0][i] == CPOSITIVE:
            #sigma_par [i] = 2.0 * sigma0[n_free]
            sigma_par [i] = sigma0[n_free]
            n_free += 1
        elif constrains[0][i] == CQUOTED:
            pmax = max(constrains [1] [i], constrains [2] [i])
            pmin = min(constrains [1] [i], constrains [2] [i])
            # same condition as in ChisqAlphaBeta: sigma0 has one value for each
            # fitted parameter
            if (pmax > pmin) & (parameters [i] <= pmax) & (parameters [i] >= pmin):
                sigma_par [i] = sigma0[n_free]
                n_free += 1
        elif constrains[0][i] == CIGNORED:
            sigma_par [i] = numpy.nan

    for i in _sort_related_parameters(constrains):
        if constrains[0][i] == CFACTOR:
            sigma_par [i] = abs(constrains[2][i])*sigma_par[int(constrains[1][i])]
        elif constrains[0][i] == CDELTA:
            sigma_par [i] = sigma_par[int(constrains[1][i])]
        elif constrains[0][i] == CSUM:
            sigma_par [i] = sigma_par[int(constrains[1][i])]

    return sigma_par

def fitpar2par(fitpar,constrains,free_index):
    newparam = []
    for i in range(len(constrains [0])):
        if constrains[0][free_index[i]] == CFREE:
            newparam.append(fitpar[i])
        elif constrains[0][free_index[i]] == CPOSITIVE:
            newparam.append(fitpar[i] * fitpar [i])
        elif abs(constrains[0][free_index[i]]) == CQUOTED:
            pmax=max(constrains[1] [free_index[i]],constrains[2] [free_index[i]])
            pmin=min(constrains[1] [free_index[i]],constrains[2] [free_index[i]])
            A = 0.5 * (pmax + pmin)
            B = 0.5 * (pmax - pmin)
            newparam.append(A + B * numpy.sin(fitpar[i]))

    return newparam

def gauss(param0,t0):
    param=numpy.array(param0)
    t=numpy.array(t0)
    dummy=2.3548200450309493*(t-param[3])/param[4]
    return param[0] + param[1] * t + param[2] * myexp(-0.5 * dummy * dummy)

def myexp(x):
    # put a (bad) filter to avoid over/underflows
    # with no python looping
    return numpy.exp(x*numpy.less(abs(x),250))-1.0 * numpy.greater_equal(abs(x),250)


def test(npoints):
    xx = numpy.arange(npoints)
    xx=numpy.resize(xx,(npoints,1))
    #yy = 1000.0 * exp (- 0.5 * (xx * xx) /15)+ 2.0 * xx + 10.5
    yy = gauss([10.5,2,1000.0,20.,15],xx)
    yy=numpy.resize(yy,(npoints,1))
    sy = numpy.sqrt(abs(yy))
    sy=numpy.resize(sy,(npoints,1))
    data = numpy.concatenate((xx, yy, sy),1)
    parameters = [0.0,1.0,900.0, 25., 10]
    stime = time.time()
    #easier to handle
    fittedpar, chisq, sigmapar = LeastSquaresFit(gauss,parameters,
                                                 xdata=xx.reshape((-1,)),
                                                 ydata=yy.reshape((-1,)),
                                                 sigmadata=sy.reshape((-1,)))
    etime = time.time()
    print("Took ",etime - stime, "seconds")
    print("chi square  = ",chisq)
    print("Fitted pars = ",fittedpar)
    print("Sigma pars  = ",sigmapar)


if __name__ == "__main__":
  import profile
  profile.run('test(10000)',"test")
  import pstats
  p=pstats.Stats("test")
  p.strip_dirs().sort_stats(-1).print_stats()
