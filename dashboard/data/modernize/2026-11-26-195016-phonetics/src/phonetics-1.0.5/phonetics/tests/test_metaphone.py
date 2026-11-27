import unittest

import phonetics


class MetaphoneTestCase(unittest.TestCase):

    def test_single_result(self):
        result = phonetics.dmetaphone("aubrey")
        self.assertEqual(result, ('APR', ''))

    def test_double_result(self):
        result = phonetics.dmetaphone("richard")
        self.assertEqual(result, ('RXRT', 'RKRT'))

    def test_general_word_list(self):
        result = phonetics.dmetaphone('Jose')
        self.assertEqual(result, ('JS', 'HS'))
        result = phonetics.dmetaphone('cambrillo')
        self.assertEqual(result, ('KMPRL', 'KMPR'))
        result = phonetics.dmetaphone('otto')
        self.assertEqual(result, ('AT', ''))
        result = phonetics.dmetaphone('aubrey')
        self.assertEqual(result, ('APR', ''))
        result = phonetics.dmetaphone('maurice')
        self.assertEqual(result, ('MRS', ''))
        result = phonetics.dmetaphone('auto')
        self.assertEqual(result, ('AT', ''))
        result = phonetics.dmetaphone('maisey')
        self.assertEqual(result, ('MS', ''))
        result = phonetics.dmetaphone('catherine')
        self.assertEqual(result, ('K0RN', 'KTRN'))
        result = phonetics.dmetaphone('geoff')
        self.assertEqual(result, ('JF', 'KF'))
        result = phonetics.dmetaphone('Chile')
        self.assertEqual(result, ('XL', ''))
        result = phonetics.dmetaphone('katherine')
        self.assertEqual(result, ('K0RN', 'KTRN'))
        result = phonetics.dmetaphone('steven')
        self.assertEqual(result, ('STFN', ''))
        result = phonetics.dmetaphone('zhang')
        self.assertEqual(result, ('JNK', ''))
        result = phonetics.dmetaphone('bob')
        self.assertEqual(result, ('PP', ''))
        result = phonetics.dmetaphone('ray')
        self.assertEqual(result, ('R', ''))
        result = phonetics.dmetaphone('Tux')
        self.assertEqual(result, ('TKS', ''))
        result = phonetics.dmetaphone('bryan')
        self.assertEqual(result, ('PRN', ''))
        result = phonetics.dmetaphone('bryce')
        self.assertEqual(result, ('PRS', ''))
        result = phonetics.dmetaphone('Rapelje')
        self.assertEqual(result, ('RPL', ''))
        result = phonetics.dmetaphone('richard')
        self.assertEqual(result, ('RXRT', 'RKRT'))
        result = phonetics.dmetaphone('solilijs')
        self.assertEqual(result, ('SLLS', ''))
        result = phonetics.dmetaphone('Dallas')
        self.assertEqual(result, ('TLS', ''))
        result = phonetics.dmetaphone('Schwein')
        self.assertEqual(result, ('XN', 'XFN'))
        result = phonetics.dmetaphone('dave')
        self.assertEqual(result, ('TF', ''))
        result = phonetics.dmetaphone('eric')
        self.assertEqual(result, ('ARK', ''))
        result = phonetics.dmetaphone('Parachute')
        self.assertEqual(result, ('PRKT', ''))
        result = phonetics.dmetaphone('brian')
        self.assertEqual(result, ('PRN', ''))
        result = phonetics.dmetaphone('randy')
        self.assertEqual(result, ('RNT', ''))
        result = phonetics.dmetaphone('Through')
        self.assertEqual(result, ('0R', 'TR'))
        result = phonetics.dmetaphone('Nowhere')
        self.assertEqual(result, ('NR', ''))
        result = phonetics.dmetaphone('heidi')
        self.assertEqual(result, ('HT', ''))
        result = phonetics.dmetaphone('Arnow')
        self.assertEqual(result, ('ARN', 'ARNF'))
        result = phonetics.dmetaphone('Thumbail')
        self.assertEqual(result, ('0MPL', 'TMPL'))

    def test_homophones(self):
        self.assertEqual(
            phonetics.dmetaphone("tolled"),
            phonetics.dmetaphone("told"))
        self.assertEqual(
            phonetics.dmetaphone("katherine"),
            phonetics.dmetaphone("catherine"))
        self.assertEqual(
            phonetics.dmetaphone("brian"),
            phonetics.dmetaphone("bryan"))

    def test_similar_names(self):
        result = phonetics.dmetaphone("Bartosz")
        self.assertEqual(result, ('PRTS', 'PRTX'))
        result = phonetics.dmetaphone("Bartosch")
        self.assertEqual(result, ('PRTX', ''))
        result = phonetics.dmetaphone("Bartos")
        self.assertEqual(result, ('PRTS', ''))

        result = set(phonetics.dmetaphone("Jablonski")).intersection(
            phonetics.dmetaphone("Yablonsky"))
        self.assertEqual(list(result), ['APLNSK'])
        result = set(phonetics.dmetaphone("Smith")).intersection(
            phonetics.dmetaphone("Schmidt"))
        self.assertEqual(list(result), ['XMT'])

    def test_various_german(self):
        result = phonetics.dmetaphone("ach")
        self.assertEqual(result, ("AX", "AK"))
        result = phonetics.dmetaphone("bacher")
        self.assertEqual(result, ("PKR", ""))
        result = phonetics.dmetaphone("macher")
        self.assertEqual(result, ("MKR", ""))

    def test_various_italian(self):
        result = phonetics.dmetaphone("bacci")
        self.assertEqual(result, ("PX", ""))
        result = phonetics.dmetaphone("bertucci")
        self.assertEqual(result, ("PRTX", ""))
        result = phonetics.dmetaphone("bellocchio")
        self.assertEqual(result, ("PLX", ""))
        result = phonetics.dmetaphone("bacchus")
        self.assertEqual(result, ("PKS", ""))
        result = phonetics.dmetaphone("focaccia")
        self.assertEqual(result, ("FKX", ""))
        result = phonetics.dmetaphone("chianti")
        self.assertEqual(result, ("KNT", ""))
        result = phonetics.dmetaphone("tagliaro")
        self.assertEqual(result, ("TKLR", "TLR"))
        result = phonetics.dmetaphone("biaggi")
        self.assertEqual(result, ("PJ", "PK"))

    def test_various_spanish(self):
        result = phonetics.dmetaphone("bajador")
        self.assertEqual(result, ("PJTR", "PHTR"))
        result = phonetics.dmetaphone("cabrillo")
        self.assertEqual(result, ("KPRL", "KPR"))
        result = phonetics.dmetaphone("gallegos")
        self.assertEqual(result, ("KLKS", "KKS"))
        result = phonetics.dmetaphone("San Jacinto")
        self.assertEqual(result, ("SNHSNT", ""))

    def test_various_french(self):
        result = phonetics.dmetaphone("rogier")
        self.assertEqual(result, ("RJ", "RKR"))
        result = phonetics.dmetaphone("breaux")
        self.assertEqual(result, ("PR", ""))

    def test_various_slavic(self):
        result = phonetics.dmetaphone("Wewski")
        self.assertEqual(result, ("ASK", "FFSK"))

    def test_various_chinese(self):
        result = phonetics.dmetaphone("zhao")
        self.assertEqual(result, ("J", ""))

    def test_dutch_origin(self):
        result = phonetics.dmetaphone("school")
        self.assertEqual(result, ("SKL", ""))
        result = phonetics.dmetaphone("schooner")
        self.assertEqual(result, ("SKNR", ""))
        result = phonetics.dmetaphone("schermerhorn")
        self.assertEqual(result, ("XRMRRN", "SKRMRRN"))
        result = phonetics.dmetaphone("schenker")
        self.assertEqual(result, ("XNKR", "SKNKR"))

    def test_ch_words(self):
        result = phonetics.dmetaphone("Charac")
        self.assertEqual(result, ("KRK", ""))
        result = phonetics.dmetaphone("Charis")
        self.assertEqual(result, ("KRS", ""))
        result = phonetics.dmetaphone("chord")
        self.assertEqual(result, ("KRT", ""))
        result = phonetics.dmetaphone("Chym")
        self.assertEqual(result, ("KM", ""))
        result = phonetics.dmetaphone("Chia")
        self.assertEqual(result, ("K", ""))
        result = phonetics.dmetaphone("chem")
        self.assertEqual(result, ("KM", ""))
        result = phonetics.dmetaphone("chore")
        self.assertEqual(result, ("XR", ""))
        result = phonetics.dmetaphone("orchestra")
        self.assertEqual(result, ("ARKSTR", ""))
        result = phonetics.dmetaphone("architect")
        self.assertEqual(result, ("ARKTKT", ""))
        result = phonetics.dmetaphone("orchid")
        self.assertEqual(result, ("ARKT", ""))

    def test_cc_words(self):
        result = phonetics.dmetaphone("accident")
        self.assertEqual(result, ("AKSTNT", ""))
        result = phonetics.dmetaphone("accede")
        self.assertEqual(result, ("AKST", ""))
        result = phonetics.dmetaphone("succeed")
        self.assertEqual(result, ("SKST", ""))

    def test_mc_words(self):
        result = phonetics.dmetaphone("mac caffrey")
        self.assertEqual(result, ("MKFR", ""))
        result = phonetics.dmetaphone("mac gregor")
        self.assertEqual(result, ("MKRKR", ""))
        result = phonetics.dmetaphone("mc crae")
        self.assertEqual(result, ("MKR", ""))
        result = phonetics.dmetaphone("mcclain")
        self.assertEqual(result, ("MKLN", ""))

    def test_gh_words(self):
        result = phonetics.dmetaphone("laugh")
        self.assertEqual(result, ("LF", ""))
        result = phonetics.dmetaphone("cough")
        self.assertEqual(result, ("KF", ""))
        result = phonetics.dmetaphone("rough")
        self.assertEqual(result, ("RF", ""))

    def test_g3_words(self):
        result = phonetics.dmetaphone("gya")
        self.assertEqual(result, ("K", "J"))
        result = phonetics.dmetaphone("ges")
        self.assertEqual(result, ("KS", "JS"))
        result = phonetics.dmetaphone("gep")
        self.assertEqual(result, ("KP", "JP"))
        result = phonetics.dmetaphone("geb")
        self.assertEqual(result, ("KP", "JP"))
        result = phonetics.dmetaphone("gel")
        self.assertEqual(result, ("KL", "JL"))
        result = phonetics.dmetaphone("gey")
        self.assertEqual(result, ("K", "J"))
        result = phonetics.dmetaphone("gib")
        self.assertEqual(result, ("KP", "JP"))
        result = phonetics.dmetaphone("gil")
        self.assertEqual(result, ("KL", "JL"))
        result = phonetics.dmetaphone("gin")
        self.assertEqual(result, ("KN", "JN"))
        result = phonetics.dmetaphone("gie")
        self.assertEqual(result, ("K", "J"))
        result = phonetics.dmetaphone("gei")
        self.assertEqual(result, ("K", "J"))
        result = phonetics.dmetaphone("ger")
        self.assertEqual(result, ("KR", "JR"))
        result = phonetics.dmetaphone("danger")
        self.assertEqual(result, ("TNJR", "TNKR"))
        result = phonetics.dmetaphone("manager")
        self.assertEqual(result, ("MNKR", "MNJR"))
        result = phonetics.dmetaphone("dowager")
        self.assertEqual(result, ("TKR", "TJR"))

    def test_pb_words(self):
        result = phonetics.dmetaphone("Campbell")
        self.assertEqual(result, ("KMPL", ""))
        result = phonetics.dmetaphone("raspberry")
        self.assertEqual(result, ("RSPR", ""))
        result = phonetics.dmetaphone("wright")
        self.assertEqual(result, ("RT", ""))
        result = phonetics.dmetaphone("right")
        self.assertEqual(result, ("RT", ""))
        result = phonetics.dmetaphone("left")
        self.assertEqual(result, ("LFT", ""))

    def test_th_words(self):
        result = phonetics.dmetaphone("Thomas")
        self.assertEqual(result, ("TMS", ""))
        result = phonetics.dmetaphone("Thames")
        self.assertEqual(result, ("TMS", ""))

if __name__ == '__main__':
    unittest.main()
