import warnings;warnings.filterwarnings('ignore')
exec(open('dni.py').read().split("for zak in")[0])
pcl=Z['pcl'];zm=np.load('n_zamk.npy');zo=np.load('n_zamk0.npy');rg=np.load('n_ranog.npy')
psc=moc2(g(['PSCH','PSCD','PSCA']));shc=np.where(np.isfinite(psc),psc,pcl); nan2=np.full((len(M),2),np.nan)
bc=np.c_[g(['B365CH','B365CD','B365CA']),nan2];mc=np.c_[g(['MaxCH','MaxCD','MaxCA']),nan2];b[:,3:]=np.nan;mx[:,3:]=np.nan
# te same mecze dla wszystkich wariantów, tylko prawdziwe ceny (najlepsza >= średnia)
ok&=(sez>=2017)&np.isfinite(zm).all(1)&np.isfinite(rg).all(1)&np.isfinite(mc[:,:3]).all(1)&np.isfinite(mx[:,:3]).all(1)&np.isfinite(bc[:,:3]).all(1)&(mc[:,0]>=g(['AvgCH'])[:,0]*.999)
print(ok.sum(),pd.Series(sez[ok]).value_counts().sort_index().to_dict())
A=lambda p:np.c_[p,nan2]
for zak in((1.8,2.6),(2.0,3.5)):
    print(zak)
    for n,p,o1,o2 in(('RANO same kursy',sh,b,mx),('RANO model',gm(rg,nn,sh),b,mx),('PRZED same kursy',shc,bc,mc),('PRZED model bez skł.',gm(zo,shc),bc,mc),('PRZED model+składy',gm(zm,shc),bc,mc),('PRZED czysty model',zm,bc,mc)):
        for on,o in(('b365',o1),('najlep',o2)): rap(dzien(A(p),o,*zak,False),n,on)
