# /*##########################################################################
#
# The PyMca X-Ray Fluorescence Toolkit
#
# Copyright (c) 2023 European Synchrotron Radiation Facility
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
__author__ = "V.A. Sole"
__contact__ = "sole@esrf.eu"
__license__ = "MIT"
__copyright__ = "European Synchrotron Radiation Facility, Grenoble, France"
import unittest
import sys
import os
import numpy
import tempfile
import shutil
from PyMca5.tests import XrfData
from PyMca5.PyMcaPhysics.xrf import FastXRFLinearFit
from PyMca5.PyMcaPhysics.xrf.XRFBatchFitOutput import OutputBuffer

try:
    import h5py

    HAS_H5PY = True
except ImportError:
    HAS_H5PY = False

class testFastXRFLinearFit(unittest.TestCase):
    _rtolLegacy = 1e-5

    def setUp(self):
        self.path = tempfile.mkdtemp(prefix="pymca")
        super(testFastXRFLinearFit, self).setUp()

    def tearDown(self):
        shutil.rmtree(self.path)

    @unittest.skipUnless(HAS_H5PY, "h5py not installed")
    def testCommand(self):
        from PyMca5.PyMcaIO import HDF5Stack1D

        # generate the data
        data, livetime = XrfData.generateXRFData()
        configuration = XrfData.generateXRFConfig()
        configuration["fit"]["stripalgorithm"] = 1

        # create HDF5 file
        fname = os.path.join(self.path, "FastXRF.h5")
        h5 = h5py.File(fname, "w")
        h5["/data"] = data
        h5["/data_int32"] = (data * 1000).astype(numpy.int32)
        h5.flush()
        h5.close()

        fastFit = FastXRFLinearFit.FastXRFLinearFit()
        fastFit.setFitConfiguration(configuration)

        outputDir = None
        outputRoot = ""
        fileEntry = ""
        fileProcess = ""
        refit = None
        filepattern = None
        begin = None
        end = None
        increment = None
        backend = None
        weight = 0
        tif = 0
        edf = 0
        csv = 0
        h5 = 1
        dat = 0
        concentrations = 0
        diagnostics = 0
        debug = 0
        overwrite = 1
        multipage = 0

        outbuffer = OutputBuffer(
            outputDir=outputDir,
            outputRoot=outputRoot,
            fileEntry=fileEntry,
            fileProcess=fileProcess,
            diagnostics=diagnostics,
            tif=tif,
            edf=edf,
            csv=csv,
            h5=h5,
            dat=dat,
            multipage=multipage,
            overwrite=overwrite,
        )

        # test standard reading
        scanlist = None
        selection = {"y": "/data"}
        dataStack = HDF5Stack1D.HDF5Stack1D([fname], selection, scanlist=scanlist)
        with outbuffer.saveContext():
            fastFit.fitMultipleSpectra(
                y=dataStack,
                weight=weight,
                refit=refit,
                concentrations=concentrations,
                outbuffer=outbuffer,
            )
        # test dynamic reading
        h5 = h5py.File(fname, "r")
        with outbuffer.saveContext():
            fastFit.fitMultipleSpectra(
                y=h5["/data"],
                weight=weight,
                refit=refit,
                concentrations=concentrations,
                outbuffer=outbuffer,
            )
        # test dynamic reading of integer data
        with outbuffer.saveContext():
            fastFit.fitMultipleSpectra(
                y=h5["/data_int32"],
                weight=weight,
                refit=refit,
                concentrations=concentrations,
                outbuffer=outbuffer,
            )

        h5.close()
        h5 = None

    def testMassFractionsIncludeAllPhotons(self):
        """
        The mass fractions do not depend on the fraction of the photons that is in the
        tails, the step or the pile-up peaks
        """
        from PyMca5.PyMcaMath.fitting import SpecfitFuns
        from PyMca5.PyMcaPhysics.xrf import ClassMcaTheory
        from PyMca5.PyMcaPhysics.xrf import ConcentrationsTool

        nChannels = 4096
        photons = 1e6
        group = "Fe K"

        def configureFit(hypermetflag, pileupFraction=0, hypermetareaflag=None):
            configuration = XrfData.generateXRFConfig()
            configuration["peaks"] = {"Fe": ["K"]}
            configuration["fit"].update({"hypermetflag": hypermetflag,
                                         "sumflag": int(pileupFraction > 0),
                                         "escapeflag": 0,
                                         "scatterflag": 0,
                                         "stripflag": 0,
                                         "continuum": 0,
                                         "linearfitflag": 1,
                                         "fitweight": 0,
                                         "strategyflag": 0,
                                         "use_limit": 1,
                                         "xmin": 1,
                                         "xmax": nChannels - 2})
            if hypermetareaflag is not None:
                configuration["fit"]["hypermetareaflag"] = hypermetareaflag
            configuration["peakshape"].update({"st_arearatio": 0.05,
                                               "st_sloperatio": 0.5,
                                               "lt_arearatio": 0.02,
                                               "lt_sloperatio": 5.0,
                                               "step_heightratio": 1e-4})
            configuration["concentrations"].update({"usematrix": 0,
                                                    "useautotime": 0,
                                                    "usemultilayersecondary": 0})
            single = (1 - pileupFraction) * photons
            configuration["detector"]["sum"] = pileupFraction * photons / single ** 2

            mcaFit = ClassMcaTheory.McaTheory()
            configuration = mcaFit.configure(configuration)
            mcaFit.setData(y=numpy.ones(nChannels))
            mcaFit.estimate()
            return mcaFit, configuration

        def simulatePeak(mcaFit):
            parameters = numpy.array(mcaFit.parameters)
            parameters[mcaFit.PARAMETERS.index(group)] = 1.0
            return mcaFit.mcatheory(parameters, numpy.arange(nChannels), summing=0)

        def massFractions(hypermetflag, pileupFraction=0, hypermetareaflag=None):
            mcaFit, configuration = configureFit(hypermetflag, pileupFraction,
                                                 hypermetareaflag)

            # spectrum with a known number of photons
            y = simulatePeak(mcaFit)
            y *= (1 - pileupFraction) * photons / y.sum()
            zero, gain = mcaFit.parameters[:2]
            y += configuration["detector"]["sum"] * SpecfitFuns.pileup(y, 0, zero, gain)
            y[y < 1e-6] = 0  # the squared weights would overflow

            # slow fit
            mcaFit.setData(y=y)
            mcaFit.estimate()
            _, result = mcaFit.startFit(digest=1)
            cTool = ConcentrationsTool.ConcentrationsTool()
            cToolConfiguration = cTool.configure()
            cToolConfiguration.update(configuration["concentrations"])
            slow = cTool.processFitResult(config=cToolConfiguration,
                                          fitresult={"result": result},
                                          fluorates=mcaFit._fluoRates)

            # fast fit
            fastFit = FastXRFLinearFit.FastXRFLinearFit()
            fast = fastFit.fitMultipleSpectra(y=numpy.stack([y, y])[numpy.newaxis],
                                              configuration=configuration,
                                              concentrations=True)
            return [slow["mass fraction"][group]] + \
                fast["massfractions"].ravel().tolist()

        expected = massFractions(1)[0]
        for hypermetflag in [1, 3, 5, 9]:
            with self.subTest(hypermetflag=hypermetflag):
                numpy.testing.assert_allclose(massFractions(hypermetflag, 0, 15),
                                              expected,
                                              rtol=2e-3)

        # The fast fit ignores pile-up
        for hypermetflag in [1, 15]:
            with self.subTest(hypermetflag=hypermetflag, pileupFraction=0.04):
                slow = massFractions(hypermetflag, 0.04, 15)[0]
                numpy.testing.assert_allclose(slow, expected, rtol=2e-3)

        # By default, the long tail and the step do not count for the element
        ratio = simulatePeak(configureFit(3)[0]).sum() / \
            simulatePeak(configureFit(15)[0]).sum()
        numpy.testing.assert_allclose(massFractions(15),
                                      expected * ratio,
                                      rtol=2e-3)

def getSuite(auto=True):
    testSuite = unittest.TestSuite()
    if auto:
        testSuite.addTest(
            unittest.TestLoader().loadTestsFromTestCase(testFastXRFLinearFit)
        )
    else:
        # use a predefined order
        testSuite.addTest(testFastXRFLinearFit("testCommand"))
        testSuite.addTest(testFastXRFLinearFit("testMassFractionsIncludeAllPhotons"))
    return testSuite


def test(auto=False):
    return unittest.TextTestRunner(verbosity=2).run(getSuite(auto=auto))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        auto = False
    else:
        auto = True
    result = test(auto)
    sys.exit(not result.wasSuccessful())
