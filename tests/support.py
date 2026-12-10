from unittest import TestCase

from concord.review import execute,open_review

DICTIONARY={'dictionary':'current','bridge':'mobility','language':'multi','labels':[
    {'code':'x-rail','family':'vehicle','meaning':'commuter rail'},
    {'code':'y-bus','family':'vehicle','meaning':'city bus'},
    {'code':'no-call','family':'background','meaning':'room sound'},
]}
LEGACY={'dictionary':'old','bridge':'mobility','language':'multi','labels':[
    {'code':'y-bus','family':'vehicle','meaning':'trolleybus'},
    {'code':'rain','family':'background','meaning':'outdoor rainfall'},
]}
BOARD={'board':'station','dictionary':'current','roles':['east','west'],'clips':[
    {'clip':'a','locator':'r-a','length_ms':200,'locale':'en'},
    {'clip':'b','locator':'r-b','length_ms':400,'locale':'zh'},
    {'clip':'c','locator':'r-c','length_ms':600,'locale':'en'},
    {'clip':'d','locator':'r-d','length_ms':800,'locale':'zh'},
]}
PROFILE={'client':'desk','version':1,'schema':'leaf','dictionary':'current','boards':['station']}
EXP={'board':'station','export':'run01'}


def form(clip, role, label, dictionary='current', revision=1):
    return {'clip':clip,'role':role,'label':label,'dictionary':dictionary,'revision':revision,
            'by':{'east':'mei','west':'park'}[role]}


def full():
    return [form('a','east','x-rail'),form('a','west','x-rail'),form('b','east','y-bus'),form('b','west','y-bus')]


def seed(conn):
    for row in [DICTIONARY,LEGACY]:
        execute(conn,'dictionary','register',row)
    execute(conn,'board','freeze',BOARD)


class ReviewCase(TestCase):
    def setUp(self):
        self.conn=self.enterContext(open_review(':memory:'))
        seed(self.conn)

    def use(self,route,**data):
        return execute(self.conn,*route.split(),data)

    def expect(self,route,inputs,**values):
        observed=self.use(route,**inputs)
        for field,value in values.items():
            with self.subTest(route=route,field=field):
                self.assertIn(field,observed)
                self.assertEqual(observed[field],value)
        return observed

    def submit(self,*events):
        return self.use('forms submit',board='station',judgments=list(events))

    def publication(self):
        self.submit(*full())
        return self.expect('export create',EXP,status='prepared',included=2,schema='leaf')

    def ticket(self):
        self.publication()
        self.use('client update',**PROFILE)
        return self.expect('pickup collect',{'client':'desk','export':'run01','request':'one'},status='collected',profile_version=1)
