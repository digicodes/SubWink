# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock
import cv2
import numpy as np

from motion import yellow_strokes, covers_strokes, without_corner_marks
from recognition import Adaptive, CaptionTracker
from vision import caption_boxes, join_ocr_lines


def item(x,y,w,h,text):
    return ([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],text,.97)


def scene():
    image = np.full((100,600,3),180,np.uint8)
    for y in (30,72):
        cv2.putText(image,'Wait now!', (211,y),0,.7,(86,86,86),5,cv2.LINE_AA)
        cv2.putText(image,'Wait now!', (211,y),0,.7,(25,235,252),2,cv2.LINE_AA)
    return image


class ReadingTests(unittest.TestCase):
    def test_partial_row_triggers_color(self):
        evidence = yellow_strokes(scene())
        self.assertIsNotNone(evidence)
        first = item(201,5,140,32,'Wait now!')
        second = item(201,44,140,32,'Wait now!')
        self.assertFalse(covers_strokes([first],evidence))
        self.assertTrue(covers_strokes([first,second],evidence))

    def test_white_background(self):
        self.assertIsNone(yellow_strokes(np.full((70,800,3),235,np.uint8)))

    def test_spaced_rows(self):
        rows = [item(550,60,190,26,'Here I am.'), item(567,137,143,24,'Where?')]
        self.assertEqual(join_ocr_lines(caption_boxes(rows)), 'Here I am. Where?')

    def test_logo_and_short_text(self):
        first = item(910,16,66,16,'LOGO')
        second = item(468,17,64,16,'Go!')
        self.assertEqual(without_corner_marks([first,second],1000), [second])
        self.assertEqual(without_corner_marks([first],1000), [])

    def test_edge_word_inside_line(self):
        pair = [item(400,16,485,25,'Can you see the'),item(896,16,81,25,'TV')]
        self.assertEqual(without_corner_marks(pair,1000), pair)

    def test_failed_read_retried(self):
        a=Adaptive(Mock(),'motion','en',False)
        a._scan=Mock(side_effect=[('',0),('Hi!',.97)])
        image=scene()
        self.assertFalse(a.read(image,join_ocr_lines)[0])
        self.assertEqual(a.read(image,join_ocr_lines)[0],'Hi!')

    def test_unstable_spacing(self):
        tracker=CaptionTracker(.08)
        self.assertIsNone(tracker.update("We are all going to the",.91,0))
        self.assertEqual(tracker.update("We are all going to the,",.96,.08),
                         "We are all going to the,")

    def test_numbers_require_independent_confirmation(self):
        tracker=CaptionTracker(.08)
        self.assertIsNone(tracker.update("Please turn to page number 11",.81,0))
        self.assertIsNone(tracker.update("Please turn to page number 12",.81,.08))
