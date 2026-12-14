# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock
from providers import repair, Session
from recognition import CaptionTracker

class Quality(unittest.TestCase):
    def test_echo_and_contractions(self):
        self.assertEqual(repair("I ’ ve met F Flynn R Rider."),"I've met Flynn Rider.")
        self.assertEqual(repair("Wait, h hang on!"),"Wait, hang on!")
        self.assertEqual(repair("Do n ' t go!"),"Don't go!")
    def test_literal(self):
        for text in ["I am a pilot.", "Take vitamin C daily.", "R. Rider", "Press X to stop.", "Press B Button", "Press t twice", "A B C", "Plan B begins.", "Level 2", "I I think so."]:
            self.assertEqual(repair(text),text)
    def test_short_tail(self):
        t=CaptionTracker(.08)
        line='I have to know what they are.'
        self.assertEqual(t.update(line,.98,0),line)
        for now in (.08,.16):
            self.assertIsNone(t.update("I have to",.97,now))
        self.assertIsNone(t.update(line,.98,.24))
        self.assertEqual(t.update("I have to!",.99,.32),"I have to!")
    def test_worse_spelling(self):
        t=CaptionTracker(.08)
        line="Where is my satchel?"
        self.assertEqual(t.update(line,.98,0),line)
        for now in (.08,.16,.24):
            self.assertIsNone(t.update("Where is my satcheI?",.79,now))
        self.assertIsNone(t.update(line,.98,.32))
    def test_real_changes(self):
        for a,b in [('Get the ball.','Get the bell.'),('Go now.', 'Go now?'),('Open gate 3.', 'Open gate 4.'),('I can go.',"I can't go.")]:
            t=CaptionTracker(.08)
            t.update(a,.98,0)
            self.assertIn(b,[t.update(b,.98,.08),t.update(b,.98,.16)])
    def test_recent_replay(self):
        send=Mock(side_effect=[{'translations':[{'text':v}]} for v in ['Neredesin?', 'Nerede bulunuyorsun?']])
        s=Session('deepl',secret='test',transport=send)
        line='Where are you?'
        result,_=s.run(line,'en','tr',None)
        s.accept(line,result)
        self.assertEqual(s.run('Where are you ?', 'en','tr',None),('Neredesin?','cache'))
        self.assertEqual(send.call_count,1)
    def test_distinct_context(self):
        send=Mock(side_effect=[{'translations':[{'text':v}]} for v in ['Ne?', 'Neyi?']])
        s=Session('deepl',secret='test',transport=send)
        s.run('What?','en','tr',None)
        s.accept("Try this.","Bunu dene.")
        self.assertEqual(s.run('What?','en','tr',None)[0],'Neyi?')
    def test_output(self):
        model=Mock(return_value=('Peki, v saçımla t ne istiyorsun?', 'demo'))
        s=Session('argos')
        self.assertEqual(s.run('So, what do you want with my hair?', 'en','tr',model)[0],'Peki, saçımla ne istiyorsun?')
        for text in ['O bir pilot.', 'A vitamini al.', 'X tuşuna bas.', 'B planı var.', 'x ve y', '5 m ilerle.', 'R. Rider']:
            self.assertEqual(Session('argos').run('test','en','tr',lambda _:(text,'demo'))[0],text)
    def test_dialogue(self):
        local=Mock(return_value=("Günün nasıl gidiyor?", "test"))
        self.assertEqual(Session("argos").run("How's your day going? Huh?",'en','tr',local)[0],"Günün nasıl gidiyor? Ha?")
        local.return_value=("Tamam, bekle.", "test")
        self.assertEqual(Session("argos").run("All right, h hang on, Blondie.",'en','tr',local)[0],"Tamam, bekle, Sarışın.")
        local.assert_called_with("All right, hang on")
        local.return_value=("Çantam nerede?","test")
        Session("argos").run("Where is my satchel?",'en','tr',local)
        local.assert_called_with("Where is my bag?")
        Session("argos").run("I was gallivanting through the forest.",'en','tr',local)
        local.assert_called_with("I was wandering through the forest.")
    def test_glossary_override(self):
        local=Mock(return_value=("Bekle, ZXQ0Q.", "test"))
        result=Session("argos","Blondie=Sarı").run("Wait, Blondie.",'en','tr',local)
        self.assertEqual(result[0],"Bekle, Sarı.")
    def test_noise_source(self):
        self.assertEqual(repair("So, v what do you want t with my hair?"),"So, what do you want with my hair?")
        for text in ['Press x and y to run.', 'It is 5 m and 7 s long.', 'I need a hand.', 'Plan B.','Find x and y.','Do you want to go?']:
            self.assertEqual(repair(text),text)
    def test_echo_names(self):
        for line in ["Flynn R Rider", "F Flynn Rider","F Flynn R Rider"]:
            self.assertEqual(repair(line),"Flynn Rider")
