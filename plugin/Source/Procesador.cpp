#include "Procesador.h"
#include "Ventana.h"

Procesador::Procesador()
    : AudioProcessor (BusesProperties().withInput  ("Entrada", juce::AudioChannelSet::stereo(), true)
                                       .withOutput ("Salida",  juce::AudioChannelSet::stereo(), true))
{
    formatos.registerBasicFormats();
    hiloDisco.startThread();
}

Procesador::~Procesador()
{
    detenerGrabacion();
    callar();
}

bool Procesador::isBusesLayoutSupported (const BusesLayout& b) const
{
    const auto s = b.getMainOutputChannelSet();
    return s == b.getMainInputChannelSet()
        && (s == juce::AudioChannelSet::mono() || s == juce::AudioChannelSet::stereo());
}

void Procesador::prepareToPlay (double sr, int bloque)
{
    if (sr != frecuencia)
        detenerGrabacion();
    frecuencia = sr;
    mezclaPrevia.setSize (2, bloque);
    previa.prepareToPlay (bloque, sr);
}

void Procesador::processBlock (juce::AudioBuffer<float>& audio, juce::MidiBuffer&)
{
    juce::ScopedNoDenormals sinDenormales;
    const int n = audio.getNumSamples(), canales = getTotalNumInputChannels();
    for (int c = canales; c < getTotalNumOutputChannels(); ++c)
        audio.clear (c, 0, n);

    if (estadoGrabacion != Grabacion::apagada && canales > 0)
    {
        bool reproduce = false;
        if (auto* cabezal = getPlayHead())
            if (auto p = cabezal->getPosition())
                reproduce = p->getIsPlaying();

        if (reproduce)
        {
            const juce::SpinLock::ScopedTryLockType l (candadoEscritor);
            if (l.isLocked() && escritor != nullptr)
            {
                const float* datos[2] { audio.getReadPointer (0), audio.getReadPointer (canales > 1 ? 1 : 0) };
                escritor->write (datos, n);
                muestras += n;
                estadoGrabacion = Grabacion::grabando;
            }
        }
        else if (estadoGrabacion == Grabacion::grabando)
            terminoSolo = true;      // el DAW paró: la ventana cierra el archivo
    }

    if (previa.isPlaying() && n <= mezclaPrevia.getNumSamples())
    {
        juce::AudioSourceChannelInfo info (&mezclaPrevia, 0, n);
        previa.getNextAudioBlock (info);
        for (int c = 0; c < getTotalNumOutputChannels(); ++c)
            audio.addFrom (c, 0, mezclaPrevia, juce::jmin (c, 1), 0, n);
    }
}

void Procesador::armar()
{
    detenerGrabacion();
    if (frecuencia <= 0)
        return;

    auto carpeta = juce::File::getSpecialLocation (juce::File::userMusicDirectory).getChildFile ("AI Stems Separator/Grabaciones");
    carpeta.createDirectory();
    archivoGrabado = carpeta.getChildFile (juce::Time::getCurrentTime().formatted ("Grabacion %Y-%m-%d %H-%M-%S.wav"));

    auto salida = archivoGrabado.createOutputStream();
    if (salida == nullptr)
        return;
    juce::WavAudioFormat wav;
    if (auto* w = wav.createWriterFor (salida.get(), frecuencia, 2, 24, {}, 0))
    {
        salida.release();
        auto nuevo = std::make_unique<Escritor> (w, hiloDisco, 1 << 17);
        const juce::SpinLock::ScopedLockType l (candadoEscritor);
        escritor = std::move (nuevo);
        muestras = 0;
        terminoSolo = false;
        estadoGrabacion = Grabacion::armada;
    }
}

void Procesador::detenerGrabacion()
{
    const bool habia = estadoGrabacion == Grabacion::grabando;
    const bool armada = estadoGrabacion != Grabacion::apagada;
    estadoGrabacion = Grabacion::apagada;
    std::unique_ptr<Escritor> viejo;
    {
        const juce::SpinLock::ScopedLockType l (candadoEscritor);
        viejo = std::move (escritor);
    }
    viejo.reset();      // termina de escribir fuera del candado
    if (habia)
        entrada = archivoGrabado;
    else if (armada)
        archivoGrabado.deleteFile();
}

void Procesador::revisarGrabacion()
{
    if (terminoSolo.exchange (false))
        detenerGrabacion();
}

void Procesador::escuchar (const juce::File& f)
{
    callar();
    if (auto* r = formatos.createReaderFor (f))
    {
        lector = std::make_unique<juce::AudioFormatReaderSource> (r, true);
        previa.setSource (lector.get(), 1 << 16, &hiloDisco, r->sampleRate);
        archivoPrevia = f;
        previa.start();
    }
}

void Procesador::callar()
{
    previa.stop();
    previa.setSource (nullptr);
    lector.reset();
    archivoPrevia = juce::File();
}

void Procesador::getStateInformation (juce::MemoryBlock& destino)
{
    juce::ValueTree t ("AIStems");
    t.setProperty ("entrada", entrada.getFullPathName(), nullptr);
    t.setProperty ("elegidos", elegidos.joinIntoString (","), nullptr);
    t.setProperty ("calidad", calidad, nullptr);
    const auto a = motor.archivos();
    for (auto& k : a.getAllKeys())
    {
        juce::ValueTree s ("Stem");
        s.setProperty ("clave", k, nullptr);
        s.setProperty ("ruta", a[k], nullptr);
        t.appendChild (s, nullptr);
    }
    juce::MemoryOutputStream o (destino, false);
    t.writeToStream (o);
}

void Procesador::setStateInformation (const void* datos, int bytes)
{
    const auto t = juce::ValueTree::readFromData (datos, (size_t) bytes);
    if (! t.hasType ("AIStems"))
        return;
    const auto ruta = t["entrada"].toString();
    entrada = ruta.isNotEmpty() ? juce::File (ruta) : juce::File();
    elegidos = juce::StringArray::fromTokens (t["elegidos"].toString(), ",", {});
    elegidos.removeEmptyStrings();
    calidad = t.getProperty ("calidad", "normal").toString();
    juce::StringPairArray a;
    for (auto s : t)
        if (juce::File (s["ruta"].toString()).existsAsFile())
            a.set (s["clave"].toString(), s["ruta"].toString());
    motor.restaurarArchivos (a);
}

juce::AudioProcessorEditor* Procesador::createEditor()          { return new Ventana (*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()        { return new Procesador(); }
