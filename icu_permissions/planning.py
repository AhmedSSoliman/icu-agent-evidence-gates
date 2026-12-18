"""Approximate paired sample-size calculation under explicit independent-patient assumptions."""
import math
from statistics import NormalDist


def paired_sample_size(p01,p10,power=.8,alpha=.05):
    if not 0<=p01<=1 or not 0<=p10<=1 or p01+p10>1 or not .5<power<1 or not 0<alpha<.5:
        raise ValueError('Invalid discordance, power or alpha')
    delta=abs(p01-p10);discordance=p01+p10
    if delta==0:return {'patients':None,'reason':'Assumed paired effect is zero'}
    z_alpha=NormalDist().inv_cdf(1-alpha/2);z_power=NormalDist().inv_cdf(power)
    n=math.ceil(((z_alpha*math.sqrt(discordance)+z_power*math.sqrt(discordance-delta**2))/delta)**2)
    return {'patients':n,'p01':p01,'p10':p10,'power':power,'alpha_two_sided':alpha,
            'assumptions':['Normal approximation to a paired binary comparison.',
                           'One independent patient-level paired outcome; repeated variants/seeds do not count as new patients.',
                           'No multiplicity, dropout or indeterminate-label adjustment.',
                           'Use development/pilot assumptions only; statistician review required for final design.']}
